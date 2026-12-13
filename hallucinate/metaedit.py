"""Tag editing and cover art management for QML. All file and network work happens on worker threads."""
import hashlib
import json
import logging
import os
import threading
import time
from urllib.parse import unquote, urlparse

from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from .core import artfetch, health, net, remote, tagedit
from .core.atomic import write_atomic
from .core.db import Database
from .core.i18n import fill, translate
from .core.scanner import Scanner
from .core.tags import _image_ext
from .library import _Reader, decorate

logger = logging.getLogger(__name__)


def _local_path(url):
    if url.startswith("file:"):
        return unquote(urlparse(url).path) if os.name != "nt" else unquote(urlparse(url).path).lstrip("/")
    return url


MUSICBRAINZ_INTERVAL = 1.1  # MusicBrainz asks for at most one request per second
FOLDER_COVER = "cover.jpg"  # the name nearly every player looks for


def _carry(db, path):
    """After this app rewrote `path`'s tags: keep its loudness measurement (the audio is the same)."""
    try:
        st = os.stat(path)
    except OSError:
        return
    db.carry_file_caches(path, st.st_mtime, st.st_size)


def _inside(path, folder):
    try:
        return os.path.commonpath([os.path.realpath(path), os.path.realpath(folder)]) == os.path.realpath(folder)
    except ValueError:  # another drive
        return False


def _as_jpeg(data):
    """JPEG bytes for a cover.jpg: a PNG is converted (Qt does it; the app has no other image library)."""
    if data[:3] == b"\xff\xd8\xff":
        return data
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QImage

    image = QImage.fromData(data)
    if image.isNull():
        raise OSError(translate("MetaEdit", "the picture couldn't be read"))
    if image.hasAlphaChannel():  # JPEG has no transparency: put it on white rather than black
        flat = QImage(image.size(), QImage.Format.Format_RGB32)
        flat.fill(0xFFFFFF)
        from PySide6.QtGui import QPainter

        painter = QPainter(flat)
        painter.drawImage(0, 0, image)
        painter.end()
        image = flat
    out = QByteArray()
    buf = QBuffer(out)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buf, "JPEG", 92):
        raise OSError(translate("MetaEdit", "the picture couldn't be saved as JPEG"))
    return bytes(out.data())


def save_folder_cover(db, album_key, files, data):
    """Save the cover as cover.jpg in the album's folder, for other players and file managers. Only when the
    album has a folder of its own: one shared with other albums (a folder of singles, say) would give them all
    this cover. Returns the folder, or "" when it was left alone. Raises OSError when it can't be written."""
    folders = {os.path.dirname(f) for f in files if f}
    if len(folders) != 1:
        return ""
    folder = folders.pop()
    if not os.path.isabs(folder) or not os.path.isdir(folder):
        return ""  # songs on a music server (or a folder that's gone): no folder here to save it in
    # another album's song directly in this folder (not in a folder below it); "!" escapes LIKE's wildcards,
    # since "\\" is Windows' separator
    base = folder.replace("!", "!!").replace("%", "!%").replace("_", "!_") + os.sep
    shared = db.conn.execute("SELECT 1 FROM tracks WHERE album_key != ? AND path LIKE ? ESCAPE '!' "
                             "AND path NOT LIKE ? ESCAPE '!' LIMIT 1",
                             (album_key, base + "%", base + "%" + os.sep + "%")).fetchone()
    if shared:
        return ""
    target = os.path.join(folder, FOLDER_COVER)
    jpeg = _as_jpeg(data)
    try:
        with open(target, "rb") as fh:
            if fh.read(len(jpeg) + 1) == jpeg:
                return folder  # already there
    except OSError:
        pass
    write_atomic(target, lambda fh: fh.write(jpeg))
    return folder


class MetadataEditor(QObject):
    busyChanged = Signal()
    prefsChanged = Signal()
    coversChanged = Signal()
    _covers_progress = Signal(object)
    changed = Signal()  # tracks or art were modified; reload the library
    saved = Signal(int)
    failed = Signal(str)
    coverResult = Signal(bool, str)
    lookupResults = Signal("QVariantList", str)  # MusicBrainz releases matching an album, or [] and why
    releaseReady = Signal("QVariantMap")  # a chosen release: {fields, tracks, matched, error}
    _mb_done = Signal(object)
    genreFound = Signal("QVariantMap")  # one album's genre from findGenre(): {genre, genres, source} or {error}
    genresChanged = Signal()
    genresFinished = Signal(str)  # the "find all" summary, for a toast
    _genres_progress = Signal(object)
    fixesChanged = Signal()
    organizeChanged = Signal()
    organizeFinished = Signal(str)  # what Organize files did, for a message
    _organize_progress = Signal(object)
    nameTagsChanged = Signal()
    _name_tags_progress = Signal(object)
    fixesFinished = Signal(str)  # a "find all" for years, track numbers or missing tags is done: the summary
    _fixes_progress = Signal(object)
    _fingerprint_ask = Signal(str, object)  # (path, queue): fingerprint a song in the decoding helper (this thread)
    _done = Signal(object)

    def __init__(self, db_path, art_dir, parent=None):
        super().__init__(parent)
        self._reader = _Reader(str(db_path), "metaedit")
        # The editor waits on these lookups; tag writing (hundreds of files for a bulk genre save) mustn't
        # make it wait, so they have their own worker.
        self._lookup = _Reader(str(db_path), "metaedit-lookup")
        self._art_dir = str(art_dir)
        self._busy = 0
        self._done.connect(self._finish)
        self._db_path = str(db_path)
        self._covers = {"busy": False, "done": 0, "total": 0, "found": 0, "current": ""}
        self._covers_stop = threading.Event()
        self._mb_done.connect(self._on_mb_done)
        self._covers_thread = None
        self._covers_progress.connect(self._apply_covers_progress)
        self._genres = {"busy": False, "done": 0, "total": 0, "found": 0, "current": "", "proposals": []}
        self._genres_stop = threading.Event()
        self._saving = {"busy": False, "done": 0, "total": 0}  # writing the kept genres to the files
        self._save_stop = threading.Event()
        self._save_refreshed = 0.0
        self._genres_thread = None
        self._genres_progress.connect(self._apply_genres_progress)
        self._sources, self._data_dir = None, None  # Discogs and Last.fm, when set up (see setSources)
        # Library health's "Find all" for years, track numbers and songs without an artist or album
        self._fixes = {"kind": "", "busy": False, "done": 0, "total": 0, "found": 0, "current": "", "proposals": []}
        self._fix_kept = {}  # other checks' suggestions waiting to be reviewed, by kind
        self._fixes_stop = threading.Event()
        self._fix_saving = {"kind": "", "busy": False, "done": 0, "total": 0}
        self._fix_save_stop = threading.Event()
        self._fixes_thread = None
        self._fixes_progress.connect(self._apply_fixes_progress)
        # Organize files: the last preview, and a move under way
        self._organize = {"busy": False, "done": 0, "total": 0, "plan": {}, "previewing": False}
        self._organize_moves = []
        self._organize_stop = threading.Event()
        self._fingerprint_ask.connect(self._fingerprint)
        self._fingerprinter = None  # (a decoding helper, started the first time songs are identified)
        self._organize_progress.connect(self._apply_organize_progress)
        # Tags from file names: the last preview (shown, and all of it)
        self._name_tags = {"plan": {}, "previewing": False}
        self._name_tags_songs = []
        self._name_tags_progress.connect(self._apply_name_tags_progress)
        settings = QSettings("hallucinate", "hallucinate")
        # Settings → Library: a cover you set is also saved as cover.jpg in the album's folder (on unless switched
        # off) and embedded in the songs if you ask (remembered from the last time)
        self._covers_to_folder = settings.value("covers/toFolder", True, type=bool)
        self._embed_covers = settings.value("covers/embed", False, type=bool)

    @Property(bool, notify=prefsChanged)
    def coversToFolder(self):
        return self._covers_to_folder

    @Slot(bool)
    def setCoversToFolder(self, on):
        self._covers_to_folder = bool(on)
        QSettings("hallucinate", "hallucinate").setValue("covers/toFolder", self._covers_to_folder)
        self.prefsChanged.emit()

    @Property(bool, notify=prefsChanged)
    def embedCovers(self):
        return self._embed_covers

    @Slot(bool)
    def setEmbedCovers(self, on):
        self._embed_covers = bool(on)
        QSettings("hallucinate", "hallucinate").setValue("covers/embed", self._embed_covers)
        self.prefsChanged.emit()

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy > 0

    def _run(self, fn, *args):
        self._busy += 1
        self.busyChanged.emit()

        def work(db):
            try:
                result = fn(db, *args)
            except tagedit.TagWriteError as exc:
                result = {"error": str(exc)}
            except OSError as exc:
                result = {"error": f"{exc.strerror or exc}"}
            except Exception as exc:  # noqa: BLE001
                logger.exception("Metadata operation failed")
                result = {"error": str(exc)}
            self._done.emit(result)

        self._reader.submit(work)

    @Slot(object)
    def _finish(self, result):
        self._busy -= 1
        self.busyChanged.emit()
        kind = result.get("kind")
        if kind == "tags":
            self.nameTagsChanged.emit()  # (whether there's a "tags from file names" to undo)
            if result.get("errors"):
                self.failed.emit("; ".join(result["errors"][:3]))
            if result.get("saved"):
                self.saved.emit(result["saved"])
                self.changed.emit()
        elif kind == "cover":
            self.coverResult.emit(result["ok"], result["message"])
            if result["ok"]:
                self.changed.emit()
        elif "error" in result:
            self.failed.emit(result["error"])
            self.coverResult.emit(False, result["error"])

    # --- tag editing -----------------------------------------------------------------
    @Slot(str, result="QVariantMap")
    def trackInfo(self, path):
        row = self._lookup.submit(lambda db: db.track_by_path(path)).result(timeout=10)
        return decorate([row])[0] if row else {}

    # --- MusicBrainz -------------------------------------------------------------------------------------
    @Slot(str, str)
    def lookupAlbum(self, artist, album):
        """Find releases matching an album on MusicBrainz; lookupResults() reports back."""
        from .core import musicbrainz, net

        if net.is_offline():
            self.lookupResults.emit([], translate("MetaEdit", "Offline mode is on, so MusicBrainz can't be searched"))
            return
        if not (album or "").strip():
            self.lookupResults.emit([], translate("MetaEdit", "The album needs a name to look it up"))
            return

        def work():
            try:
                found = musicbrainz.search_releases(artist, album)
                self._mb_done.emit(("results", found, "" if found else translate("MetaEdit", "MusicBrainz has no album by that name")))
            except (OSError, ValueError, KeyError) as exc:
                self._mb_done.emit(("results", [], fill(translate("MetaEdit", "Couldn't reach MusicBrainz: %1"), net.describe(exc))))

        threading.Thread(target=work, name="musicbrainz", daemon=True).start()

    @Slot(str, str)
    def chooseRelease(self, release_id, album_key):
        """Fetch a release and pair its tracks with the album's songs (by disc and track order, when the
        counts agree); releaseReady() hands over what to fill in."""
        from .core import musicbrainz

        songs = self._lookup.submit(lambda db: db.album_tracks(album_key)).result(timeout=10) if album_key else []

        def work():
            try:
                rel = musicbrainz.release(release_id)
            except (OSError, ValueError, KeyError) as exc:
                self._mb_done.emit(("release", {"error": fill(translate("MetaEdit", "Couldn't fetch that release: %1"), net.describe(exc))}, ""))
                return
            pairs = musicbrainz.match_tracks([dict(s) for s in songs], rel["tracks"])
            self._mb_done.emit(("release", {
                "fields": {"album": rel["title"], "album_artist": rel["artist"], "year": rel["year"], "genre": rel["genre"]},
                "tracks": [{"path": p, "title": t["title"], "track_no": t["number"],
                            "disc_no": t["disc"] if rel["discs"] > 1 else 0, "artist": t["artist"]} for p, t in pairs],
                "matched": len(pairs), "songs": len(songs), "releaseTracks": len(rel["tracks"]), "error": "",
            }, ""))

        threading.Thread(target=work, name="musicbrainz", daemon=True).start()

    @Slot(object)
    def _on_mb_done(self, result):
        kind, value, message = result
        if kind == "results":
            self.lookupResults.emit(value, message)
        elif kind == "genre":
            self.genreFound.emit(value)
        else:
            self.releaseReady.emit(value)

    @Slot("QVariantList")
    def saveTrackTags(self, items):
        """Write each song its own tags: [{path, title, track_no, disc_no, artist}] (from a MusicBrainz match)."""
        items = [dict(i) for i in items]

        def save_each(db, rows):
            pairs = []
            for row in rows:
                path = row.pop("path")
                pairs.append((path, {k: str(v) for k, v in row.items() if v not in (None, "", 0)}))
            return self._save_each(db, pairs)

        self._run(save_each, items)

    @Slot("QVariantList", "QVariantMap")
    def saveTags(self, paths, fields):
        paths, fields = list(paths), dict(fields)
        self._run(self._save_tags, paths, fields)

    def _save_tags(self, db, paths, fields):
        return self._save_each(db, [(path, fields) for path in paths])

    def _save_each(self, db, pairs):
        """Write each song its own fields ([(path, fields)]), then read them all back in one go: setting up the
        reading looks at every album's cover, so once per song was most of the time on a big library."""
        errors, ok = [], []
        for path, fields in pairs:
            try:
                tagedit.write_tags(path, fields)
                _carry(db, path)
                ok.append(path)
            except tagedit.TagWriteError as exc:
                errors.append(f"{os.path.basename(path)}: {exc}")
        if ok:
            Scanner(db, self._art_dir).refresh_files(ok)
        return {"kind": "tags", "saved": len(ok), "errors": errors}

    # --- cover art -----------------------------------------------------------------------
    def _store_cover(self, db, album_key, data, embed, to_folder=None):
        if not (data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff"):
            raise tagedit.TagWriteError(translate("MetaEdit", "Not a PNG or JPEG image"))
        to_folder = self._covers_to_folder if to_folder is None else to_folder
        name = f"{album_key}-{hashlib.sha1(data, usedforsecurity=False).hexdigest()[:8]}{_image_ext(data)}"
        path = os.path.join(self._art_dir, name)
        os.makedirs(self._art_dir, exist_ok=True)
        write_atomic(path, lambda fh: fh.write(data))
        before = db.chosen_art(album_key)
        db.set_chosen_art(album_key, path)  # the scanner keeps it from now on
        db.commit()
        if before and before != path and _inside(before, self._art_dir) and not db.art_in_use(before):
            try:
                os.unlink(before)  # the cover it replaces, if nothing else shows it
            except OSError:
                pass
        problems = []
        saved_in = ""
        if to_folder:
            try:
                saved_in = save_folder_cover(db, album_key,
                                             [t.get("file") or t["path"] for t in db.album_tracks(album_key)], data)
            except OSError as exc:
                problems.append(f"cover.jpg: {exc.strerror or exc}")
        if embed:
            for t in db.album_tracks(album_key):
                try:
                    tagedit.embed_cover(t["path"], data)
                    _carry(db, t["path"])
                except tagedit.TagWriteError as exc:
                    problems.append(f"{os.path.basename(t['path'])}: {exc}")
            Scanner(db, self._art_dir).refresh_files([t["path"] for t in db.album_tracks(album_key)])
        msg = (translate("MetaEdit", "Cover updated and saved as cover.jpg in the album's folder") if saved_in
               else translate("MetaEdit", "Cover updated"))
        if problems:
            msg += " " + fill(translate("MetaEdit", "(couldn't save it in: %1)"), "; ".join(problems[:2]))
        return {"kind": "cover", "ok": True, "message": msg}

    @Slot(str, str, bool)
    def setCoverFromFile(self, album_key, url, embed):
        def store(db, k, u, e):
            with open(_local_path(u), "rb") as fh:  # (closed at once, not whenever the collector gets to it)
                data = fh.read(artfetch.MAX_BYTES)
            return self._store_cover(db, k, data, e)

        self._run(store, album_key, url, embed)

    @Slot(str, str, str, bool)
    def fetchCover(self, album_key, artist, album, embed):
        def work(db, key, art, alb, emb):
            try:
                data = artfetch.fetch_cover(art, alb)
            except artfetch.ServiceError as exc:  # their servers, already worded for people
                return {"kind": "cover", "ok": False, "message": str(exc)}
            except OSError as exc:
                return {"kind": "cover", "ok": False, "message": fill(translate("MetaEdit", "Couldn't fetch the cover: %1"), net.describe(exc))}
            if not data:
                return {"kind": "cover", "ok": False, "message": translate("MetaEdit", "No cover found online")}
            return self._store_cover(db, key, data, emb)

        self._run(work, album_key, artist, album, embed)

    # --- every missing cover at once ---------------------------------------------------
    @Property(bool, notify=coversChanged)
    def coversBusy(self):
        return self._covers["busy"]

    @Property(int, notify=coversChanged)
    def coversDone(self):
        return self._covers["done"]

    @Property(int, notify=coversChanged)
    def coversTotal(self):
        return self._covers["total"]

    @Property(int, notify=coversChanged)
    def coversFound(self):
        return self._covers["found"]

    @Property(str, notify=coversChanged)
    def coversCurrent(self):
        return self._covers["current"]

    @Slot()
    def fetchMissingCovers(self):
        """Look up every album without a cover online, one by one (MusicBrainz allows a request a second)."""
        if self._covers["busy"]:
            return
        self._covers_stop.clear()
        self._covers = {"busy": True, "done": 0, "total": 0, "found": 0, "current": ""}
        self.coversChanged.emit()
        self._covers_thread = threading.Thread(target=self._fetch_covers, name="covers", daemon=True)
        self._covers_thread.start()

    @Slot()
    def cancelCovers(self):
        self._covers_stop.set()

    def _fetch_covers(self, sleep=time.sleep):
        db = Database(self._db_path)
        found = done = 0
        try:
            albums = [a for a in health.missing_covers_all(db)
                      if (a.get("album") or "").strip() and a.get("album") != health.UNKNOWN_ALBUM]
            self._covers_progress.emit({"total": len(albums)})
            last = 0.0
            for album in albums:
                if self._covers_stop.is_set() or net.is_offline():
                    break
                self._covers_progress.emit({"current": album["album"]})
                wait = MUSICBRAINZ_INTERVAL - (time.monotonic() - last)
                if wait > 0:
                    sleep(wait)
                last = time.monotonic()
                try:
                    data = artfetch.fetch_cover(album.get("album_artist") or "", album["album"])
                    if data:
                        self._store_cover(db, album["album_key"], data, False)
                        found += 1
                except (OSError, tagedit.TagWriteError) as exc:
                    logger.info("No cover found for an album: %s", exc)
                done += 1
                self._covers_progress.emit({"done": done, "found": found, "reload": bool(found) and found % 10 == 0})
        except Exception:  # noqa: BLE001
            logger.exception("Fetching covers failed")
        finally:
            db.close()
            self._covers_progress.emit({"busy": False, "current": "", "reload": found > 0, "finished": True})

    @Slot(object)
    def _apply_covers_progress(self, update):
        reload_ = update.pop("reload", False)
        finished = update.pop("finished", False)
        self._covers.update(update)
        self.coversChanged.emit()
        if reload_:
            self.changed.emit()
        if finished:
            self.coverResult.emit(True, f"Found {self._covers['found']} of {self._covers['done']} covers")

    # --- genres from MusicBrainz, Discogs and Last.fm ----------------------------------------------------
    def setSources(self, sources, data_dir):
        """The OnlineSources (Discogs token, Last.fm key, which ones to ask) and where to keep the genre list."""
        self._sources, self._data_dir = sources, data_dir

    def _genre_lookup(self):
        """find(artist, album, artist_cache) asking every source that's set up. Called on the window's thread
        (it reads settings); the function it returns runs on a worker."""
        from .core import genrefinder, genrelist

        src = self._sources
        use = src.genre_sources() if src else ("MusicBrainz",)
        lastfm_key = src.lastfm_key() if src and "Last.fm" in use else ""
        data_dir = self._data_dir
        token = src.discogs_token(0) if src and "Discogs" in use else ""  # (never waits on a locked keyring)
        known = []

        def find(artist, album, cache=None):
            if lastfm_key and data_dir and not known:
                known.append(genrelist.known(data_dir))
            return genrefinder.find(artist, album, discogs_token=token, lastfm_key=lastfm_key,
                                    known=known[0] if known else None, artist_cache=cache, use=use)

        return find

    @Slot(str, str)
    def findGenre(self, artist, album):
        """Look up one album's genres; genreFound() reports back. Nothing is written: the editor fills its
        Genre field and you save as usual."""
        if net.is_offline():
            self.genreFound.emit({"error": translate("MetaEdit", "Offline mode is on, so genres can't be looked up")})
            return
        if not (album or "").strip():
            self.genreFound.emit({"error": translate("MetaEdit", "The song needs an album name to look up its genre")})
            return
        find = self._genre_lookup()

        def work():
            try:
                found = find(artist, album)
                self._mb_done.emit(("genre", found or {"error": translate("MetaEdit", "No genre was found for this album")}, ""))
            except (OSError, ValueError, KeyError) as exc:
                self._mb_done.emit(("genre", {"error": fill(translate("MetaEdit", "Couldn't look it up: %1"), net.describe(exc))}, ""))

        threading.Thread(target=work, name="musicbrainz-genre", daemon=True).start()

    @Property(bool, notify=genresChanged)
    def genresBusy(self):
        return self._genres["busy"]

    @Property(int, notify=genresChanged)
    def genresDone(self):
        return self._genres["done"]

    @Property(int, notify=genresChanged)
    def genresTotal(self):
        return self._genres["total"]

    @Property(int, notify=genresChanged)
    def genresFound(self):
        return self._genres["found"]

    @Property(str, notify=genresChanged)
    def genresCurrent(self):
        return self._genres["current"]

    @Property(bool, notify=genresChanged)
    def genresSaving(self):
        """The kept genres are being written to the songs (it takes a while for a few hundred albums)."""
        return self._saving["busy"]

    @Property(int, notify=genresChanged)
    def genresSaved(self):
        return self._saving["done"]

    @Property(int, notify=genresChanged)
    def genresToSave(self):
        return self._saving["total"]

    @Slot()
    def stopSavingGenres(self):
        """Stop after the album being written; the ones done so far keep their genre."""
        self._save_stop.set()

    @Property("QVariantList", notify=genresChanged)
    def genreProposals(self):
        """What the last "find all" turned up, waiting to be checked and saved:
        [{album_key, album, artist, genre (the suggested ones, "IDM; Ambient"), genres (every one found),
        source ("album" | "artist"), sources (where they came from), songs}]."""
        return list(self._genres["proposals"])

    @Slot()
    def findMissingGenres(self):
        """Look up a genre for every album without one, about one request a second. Nothing is written until
        saveGenres() is called with the ones you keep."""
        if self._genres["busy"] or self._saving["busy"]:
            return  # (while saving, it would find the albums not written yet all over again)
        self._genres_stop.clear()
        self._genres = {"busy": True, "done": 0, "total": 0, "found": 0, "current": "", "proposals": []}
        self.genresChanged.emit()
        self._genres_thread = threading.Thread(target=self._fetch_genres, args=(self._genre_lookup(),),
                                               name="genres", daemon=True)
        self._genres_thread.start()

    @Slot()
    def cancelGenres(self):
        self._genres_stop.set()

    @Slot()
    def clearGenreProposals(self):
        self._genres["proposals"] = []
        self.genresChanged.emit()

    def _fetch_genres(self, find):
        db = Database(self._db_path)
        found, proposals, artists = 0, [], {}
        try:
            albums = [a for a in health.missing_genre_all(db)
                      if (a.get("album") or "").strip() and a.get("album") != health.UNKNOWN_ALBUM]
            self._genres_progress.emit({"total": len(albums)})
            for done, album in enumerate(albums, start=1):
                if self._genres_stop.is_set() or net.is_offline():
                    break
                self._genres_progress.emit({"current": album["album"]})
                artist = album.get("album_artist") or ""
                if artist == health.UNKNOWN_ARTIST:
                    artist = ""
                try:
                    hit = find(artist, album["album"], artists)
                except (OSError, ValueError, KeyError) as exc:
                    logger.info("No genre found for an album: %s", exc)
                    hit = None
                if hit:
                    found += 1
                    proposals.append({"album_key": album["album_key"], "album": album["album"], "artist": artist,
                                      "genre": hit["genre"], "genres": hit["genres"], "source": hit["source"],
                                      "sources": hit.get("sources", []),
                                      "songs": int(album.get("n") or 0)})
                self._genres_progress.emit({"done": done, "found": found})
        except Exception:  # noqa: BLE001
            logger.exception("Finding genres failed")
        finally:
            db.close()
            self._genres_progress.emit({"busy": False, "current": "", "proposals": proposals, "finished": True})

    @Slot(object)
    def _apply_genres_progress(self, update):
        if "saved" in update:  # writing the kept genres: one more album done
            self._saving.update(done=update["saved"], busy=not update.get("over", False))
            self.genresChanged.emit()
            now = time.monotonic()
            if update.get("over") or now - self._save_refreshed > 5:
                self._save_refreshed = now
                self.changed.emit()  # the library's counts (Albums without a genre) follow as it goes
            return
        finished = update.pop("finished", False)
        self._genres.update(update)
        self.genresChanged.emit()
        if finished:
            g = self._genres
            stopped = g["done"] < g["total"]
            self.genresFinished.emit(fill(translate("MetaEdit", "Found genres for %1 of %2 albums (stopped early). Check them, then save.")
                                          if stopped else translate("MetaEdit", "Found genres for %1 of %2 albums. Check them, then save."),
                                          g["found"], g["done"]))

    @Slot("QVariantList")
    def saveGenres(self, items):
        """Write each album's chosen genre to its songs: [{album_key, genre}]."""
        from .core import genres as genre_names

        items = [(str(i["album_key"]), genre_names.join(genre_names.split(str(i.get("genre") or ""))))
                 for i in items]
        items = [(key, genre) for key, genre in items if genre]

        def save_all(db, pairs):
            total = {"kind": "tags", "saved": 0, "errors": []}
            albums = 0
            try:
                for key, genre in pairs:
                    if self._save_stop.is_set():
                        break
                    tracks = db.album_tracks(key)
                    if any((t.get("genre") or "").strip() for t in tracks):
                        # you've given it a genre since it was looked up: yours stays
                        albums += 1
                        self._genres_progress.emit({"saved": albums})
                        continue
                    paths = [t["path"] for t in tracks]
                    try:
                        result = self._save_tags(db, paths, {"genre": genre})
                    except Exception as exc:  # noqa: BLE001 - one album that can't be written doesn't stop the rest
                        logger.warning("Could not save an album's genre: %s", exc)
                        result = {"saved": 0, "errors": [str(exc)]}
                    total["saved"] += result["saved"]
                    total["errors"] += result["errors"]
                    albums += 1
                    self._genres_progress.emit({"saved": albums})
            finally:
                self._genres_progress.emit({"saved": albums, "over": True})
            return total

        self._genres["proposals"] = []
        if items:
            self._save_stop.clear()
            self._save_refreshed = time.monotonic()
            self._saving = {"busy": True, "done": 0, "total": len(items)}
            self._run(save_all, items)
        self.genresChanged.emit()

    # --- organize files from their tags ------------------------------------------------------------
    def _organize_journal(self):
        return os.path.join(os.path.dirname(os.path.abspath(self._db_path)), "organize-journal.json")

    @Property("QVariantMap", constant=True)
    def organizePresets(self):
        """The ready-made patterns, by name."""
        from .core import organize
        return dict(organize.PRESETS)

    @Property(bool, notify=organizeChanged)
    def organizeBusy(self):
        return self._organize["busy"]

    @Property(bool, notify=organizeChanged)
    def organizePreviewing(self):
        return self._organize["previewing"]

    @Property(int, notify=organizeChanged)
    def organizeDone(self):
        return self._organize["done"]

    @Property(int, notify=organizeChanged)
    def organizeTotal(self):
        return self._organize["total"]

    @Property("QVariantMap", notify=organizeChanged)
    def organizePlan(self):
        """The last preview: {"moves": [{"from", "to", "title"}] (paths inside their library folder; the first
        500), "count", "same" (already in place), "skipped", "error" (a bad pattern)}."""
        return dict(self._organize["plan"])

    @Property(bool, notify=organizeChanged)
    def organizeCanUndo(self):
        return os.path.isfile(self._organize_journal())

    @Slot(str, "QVariantList")
    def previewOrganize(self, pattern, album_keys):
        """Work out where every song (or those of `album_keys`) would go; nothing moves (see organizePlan)."""
        from .core import organize

        keys = [str(k) for k in album_keys or []]
        self._organize["previewing"] = True
        self.organizeChanged.emit()

        def work(db):
            try:
                tracks = [t for k in keys for t in db.album_tracks(k)] if keys else db.tracks()
                folders = db.folders()
                p = organize.plan(tracks, folders, pattern)

                def rel(path):
                    root = organize._root_of(os.path.normpath(path), folders) or os.path.dirname(path)
                    return os.path.relpath(path, root)
                shown = [{"from": rel(m["src"]), "to": rel(m["dst"]), "title": m["title"]} for m in p["moves"][:500]]
                self._organize_progress.emit({"plan": {"moves": shown, "count": len(p["moves"]), "same": p["same"],
                                                       "skipped": len(p["skipped"]), "error": ""},
                                              "moves": p["moves"], "previewing": False})
            except organize.PatternError as exc:
                why = {"unknown": fill(translate("MetaEdit", "There's no part called %1"), "{%s}" % exc.part),
                       "title": translate("MetaEdit", "The pattern needs {title}, so every song gets its own name"),
                       "dots": translate("MetaEdit", "A folder can't be called ..")}.get(exc.kind, str(exc))
                self._organize_progress.emit({"plan": {"moves": [], "count": 0, "same": 0, "skipped": 0, "error": why},
                                              "moves": [], "previewing": False})
            except Exception:  # noqa: BLE001
                logger.exception("Organize preview failed")
                self._organize_progress.emit({"plan": {}, "moves": [], "previewing": False})

        self._lookup.submit(work)

    @Slot()
    def organize(self):
        """Move the songs of the last preview where it showed (never over a file); the library follows."""
        from .core import organize

        moves = list(self._organize_moves)
        if not moves or self._organize["busy"] or self._organize["previewing"]:
            return  # (mid-preview, the moves shown are about to change)
        self._organize_stop.clear()
        self._organize.update(busy=True, done=0, total=len(moves))
        self.organizeChanged.emit()
        journal = self._organize_journal()

        def work(db):
            try:
                result = organize.apply(db, Scanner(db, self._art_dir), moves, db.folders(), journal,
                                        progress=lambda n: self._organize_progress.emit({"done": n}),
                                        stop=self._organize_stop.is_set)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Organizing files failed")
                result = {"moved": 0, "errors": [str(exc)]}
            self._organize_progress.emit({"finished": result, "undo": False})
            return {"kind": "organize"}

        self._run(work)

    @Slot()
    def stopOrganizing(self):
        self._organize_stop.set()

    @Slot()
    def undoOrganize(self):
        """Put back what the last Organize files moved."""
        from .core import organize

        if self._organize["busy"] or not os.path.isfile(self._organize_journal()):
            return
        self._organize.update(busy=True, done=0, total=0)
        self.organizeChanged.emit()
        journal = self._organize_journal()

        def work(db):
            try:
                result = organize.undo(db, Scanner(db, self._art_dir), journal, db.folders())
            except Exception as exc:  # noqa: BLE001
                logger.exception("Undoing the organize failed")
                result = {"moved": 0, "errors": [str(exc)]}
            self._organize_progress.emit({"finished": result, "undo": True})
            return {"kind": "organize"}

        self._run(work)

    @Slot(object)
    def _apply_organize_progress(self, update):
        if "moves" in update:
            self._organize_moves = update.pop("moves")
        finished = update.pop("finished", None)
        undo = update.pop("undo", False)
        self._organize.update(update)
        if finished is not None:
            self._organize.update(busy=False, plan={})
            self._organize_moves = []
            n, errors = finished["moved"], finished["errors"]
            text = (fill(translate("MetaEdit", "Songs put back where they were: %1"), n) if undo
                    else fill(translate("MetaEdit", "Songs moved: %1"), n))
            if errors:
                text += "  ·  " + fill(translate("MetaEdit", "not moved: %1 (%2)"), len(errors), errors[0])
            self.organizeChanged.emit()
            self.changed.emit()  # the library: new paths
            self.organizeFinished.emit(text)
            return
        self.organizeChanged.emit()

    # --- tags from file names -----------------------------------------------------------------------------
    def _name_tags_journal(self):
        return os.path.join(os.path.dirname(os.path.abspath(self._db_path)), "name-tags-journal.json")

    @Property("QStringList", constant=True)
    def nameTagPresets(self):
        from .core import namepattern
        return list(namepattern.PRESETS)

    @Property(bool, notify=nameTagsChanged)
    def nameTagsPreviewing(self):
        return self._name_tags["previewing"]

    @Property("QVariantMap", notify=nameTagsChanged)
    def nameTagsPlan(self):
        """The last preview: {"songs": [{"path", "name", "changes": {field: [now, new]}}] (the first 500), "count",
        "same", "unmatched", "skipped", "error" (a bad pattern)}."""
        return dict(self._name_tags["plan"])

    @Property(bool, notify=nameTagsChanged)
    def nameTagsCanUndo(self):
        return os.path.isfile(self._name_tags_journal())

    @Slot(str, "QVariantList")
    def previewNameTags(self, pattern, paths):
        """What `pattern` reads from these songs' file names (see nameTagsPlan); nothing is written."""
        from .core import namepattern

        paths = [str(p) for p in paths or [] if p]
        self._name_tags["previewing"] = True
        self.nameTagsChanged.emit()

        def work(db):
            try:
                tracks = [t for t in (db.track_by_path(p) for p in paths) if t]
                p = namepattern.plan(tracks, pattern)
                plan = {"songs": p["songs"][:500], "count": len(p["songs"]), "same": p["same"],
                        "unmatched": p["unmatched"], "skipped": p["skipped"], "error": ""}
                self._name_tags_progress.emit({"plan": plan, "songs": p["songs"]})
            except namepattern.PatternError as exc:
                why = {"unknown": fill(translate("MetaEdit", "There's no part called %1"), "{%s}" % exc.part),
                       "empty": translate("MetaEdit", "The pattern needs at least one part to read, such as {title}"),
                       "twice": fill(translate("MetaEdit", "%1 is in the pattern twice"), "{%s}" % exc.part),
                       "dots": translate("MetaEdit", "A folder part of the pattern is empty"),
                       "long": translate("MetaEdit", "The pattern has too many parts")}.get(exc.kind, str(exc))
                self._name_tags_progress.emit({"plan": {"songs": [], "count": 0, "same": 0, "unmatched": 0,
                                                        "skipped": 0, "error": why}, "songs": []})
            except Exception:  # noqa: BLE001
                logger.exception("Tags from file names: preview failed")
                self._name_tags_progress.emit({"plan": {}, "songs": []})

        self._lookup.submit(work)

    @Slot(object)
    def _apply_name_tags_progress(self, update):
        self._name_tags_songs = update.get("songs", [])
        self._name_tags.update(plan=update.get("plan", {}), previewing=False)
        self.nameTagsChanged.emit()

    @Slot()
    def saveNameTags(self):
        """Write what the last preview showed. What the files had before is kept, so undoNameTags() can put it
        back."""
        from .core.tags import _get, _open, _plain_tags

        songs = list(self._name_tags_songs)
        if not songs or self._name_tags["previewing"]:
            return
        journal = self._name_tags_journal()
        read_as = {"title": "title", "artist": "artist", "album": "album", "album_artist": "album_artist",
                   "track_no": "track", "disc_no": "disc", "year": "year"}

        def work(db):
            before, pairs = [], []
            for song in songs:
                fields = {k: str(v[1]) for k, v in song["changes"].items()}
                f = _open(song["path"])
                tags = getattr(f, "tags", None)
                had = {k: _get(tags, read_as[k]) for k in fields}
                ext = os.path.splitext(song["path"])[1].lower()
                if tags is None and ext in (".wav", ".wave", ".aif", ".aiff", ".aifc"):
                    # (a WAV or AIFF named only in its own text chunks: the tag written now would hide those, so
                    # it carries them; undo leaves them in the tag, which says the same)
                    plain = _plain_tags(song["path"], ext)
                    for k, plain_key in (("title", "title"), ("artist", "artist"), ("album", "album"),
                                         ("track_no", "track"), ("year", "year"), ("genre", "genre")):
                        if k not in fields and plain.get(plain_key):
                            fields[k] = plain[plain_key]
                before.append({"path": song["path"], "fields": had})
                pairs.append((song["path"], fields))
            data = json.dumps(before).encode()
            write_atomic(journal, lambda fh: fh.write(data))
            return self._save_each(db, pairs)

        self._name_tags_songs = []
        self._name_tags["plan"] = {}
        self._run(work)
        self.nameTagsChanged.emit()

    @Slot()
    def undoNameTags(self):
        """Put back the tags the last "tags from file names" replaced."""
        journal = self._name_tags_journal()
        try:
            with open(journal, encoding="utf-8") as fh:
                before = json.load(fh)
        except (OSError, ValueError):
            return
        pairs = [(b["path"], {k: str(v) for k, v in (b.get("fields") or {}).items()})
                 for b in before if isinstance(b, dict) and isinstance(b.get("path"), str)]

        def work(db):
            result = self._save_each(db, [(p, f) for p, f in pairs if os.path.isfile(p)])
            try:
                os.remove(journal)
            except OSError:
                pass
            return result

        self._run(work)

    # --- years, track numbers and missing artist/album, for Library health -----------------------------
    FIX_KINDS = ("year", "numbers", "untagged", "identify")

    @Property(str, notify=fixesChanged)
    def fixKind(self):
        """Which check the last "Find all" (or the save running now) was for: "year", "numbers", "untagged"."""
        return self._fix_saving["kind"] if self._fix_saving["busy"] else self._fixes["kind"]

    @Property(bool, notify=fixesChanged)
    def fixesBusy(self):
        return self._fixes["busy"]

    @Property(int, notify=fixesChanged)
    def fixesDone(self):
        return self._fixes["done"]

    @Property(int, notify=fixesChanged)
    def fixesTotal(self):
        return self._fixes["total"]

    @Property(int, notify=fixesChanged)
    def fixesFound(self):
        return self._fixes["found"]

    @Property(str, notify=fixesChanged)
    def fixesCurrent(self):
        return self._fixes["current"]

    @Property(bool, notify=fixesChanged)
    def fixesSaving(self):
        return self._fix_saving["busy"]

    @Property(int, notify=fixesChanged)
    def fixesSaved(self):
        return self._fix_saving["done"]

    @Property(int, notify=fixesChanged)
    def fixesToSave(self):
        return self._fix_saving["total"]

    @Property("QVariantList", notify=fixesChanged)
    def fixProposals(self):
        """What the last "Find all" turned up, waiting to be checked and saved. Every one has kind, key, title
        (the album, or for missing tags what was guessed), artist, songs, source ("names" | "MusicBrainz") and
        note; then by kind: year → year; numbers → tracks [{path, title, track_no, disc_no}];
        untagged → album, paths, folder, fill_artist, fill_album (which gaps the guess fills)."""
        return list(self._fixes["proposals"])

    @Property("QVariantMap", notify=fixesChanged)
    def fixCounts(self):
        """How many suggestions each check has waiting to be reviewed ({"year": 3, ...}): each keeps its own, so
        finding track numbers doesn't throw away years found and not looked at yet."""
        kept = dict(self._fix_kept)
        if self._fixes["kind"]:
            kept[self._fixes["kind"]] = self._fixes["proposals"]
        return {k: len(v) for k, v in kept.items() if v}

    @Slot(str)
    def reviewFixes(self, kind):
        """Bring a check's waiting suggestions up for the review (fixProposals, fixKind)."""
        if kind not in self.FIX_KINDS or self._fixes["busy"] or kind == self._fixes["kind"]:
            return
        if self._fixes["kind"]:
            self._fix_kept[self._fixes["kind"]] = self._fixes["proposals"]
        self._fixes = {"kind": kind, "busy": False, "done": 0, "total": 0, "found": 0, "current": "",
                       "proposals": self._fix_kept.pop(kind, [])}
        self.fixesChanged.emit()

    @Slot("QVariantList")
    def identifySongs(self, paths):
        """Identify these songs by their sound (a song's menu), as "Find all" does for Library health's."""
        self.findFixes("identify", [str(p) for p in paths or [] if p])

    @Slot(str)
    def findFixes(self, kind, paths=None):
        """Suggest a year for every album without one, track numbers for every album without them, or an artist
        and album for every song without them, from folder and file names and (unless offline) MusicBrainz, about
        one album a second. Nothing is written until saveFixes() is called with the ones you keep."""
        if kind not in self.FIX_KINDS or self._fixes["busy"] or self._fix_saving["busy"]:
            return
        self._fixes_stop.clear()
        if self._fixes["kind"] and self._fixes["kind"] != kind and self._fixes["proposals"]:
            self._fix_kept[self._fixes["kind"]] = self._fixes["proposals"]  # (still there to review)
        self._fix_kept.pop(kind, None)
        self._fixes = {"kind": kind, "busy": True, "done": 0, "total": 0, "found": 0, "current": "", "proposals": []}
        self.fixesChanged.emit()
        if kind == "identify":
            target, args = self._identify, (paths, self._acoustid_key())
        else:
            target, args = self._fetch_fixes, (kind, not net.is_offline())
        self._fixes_thread = threading.Thread(target=target, args=args, name="tag-fixes", daemon=True)
        self._fixes_thread.start()

    @Slot()
    def cancelFixes(self):
        self._fixes_stop.set()

    @Slot()
    def stopSavingFixes(self):
        """Stop after the album being written; the ones done so far keep what was saved."""
        self._fix_save_stop.set()

    @Slot()
    def clearFixProposals(self):
        self._fixes["proposals"] = []
        self.fixesChanged.emit()

    def _fetch_fixes(self, kind, online, search=None, release=None):
        from .core import musicbrainz, tagfixes

        search = search or (lambda artist, album: musicbrainz.search_releases(artist, album, limit=10))
        release = release or musicbrainz.release
        db = Database(self._db_path)
        found, proposals = 0, []

        def looked_up(fn, *args):
            if not online or net.is_offline():
                return None
            try:
                return fn(*args)
            except (OSError, ValueError, KeyError) as exc:
                logger.info("MusicBrainz lookup failed: %s", exc)
                return None

        try:
            if kind == "untagged":
                rows = db._rows("SELECT path, artist, album FROM tracks WHERE artist = ? OR album = ? ORDER BY path",
                                (health.UNKNOWN_ARTIST, health.UNKNOWN_ALBUM))
                rows = [r for r in rows if not remote.is_remote(r["path"]) and os.path.isfile(r["path"])]
                self._fixes_progress.emit({"total": len(rows)})
                for g in tagfixes.untagged_groups(rows, db.folders()):
                    proposals.append({"kind": kind, "key": g["folder"], "title": g["album"], "artist": g["artist"],
                                      "album": g["album"], "paths": g["paths"], "folder": g["folder"],
                                      "fill_artist": bool(g["artist"]), "fill_album": bool(g["album"]),
                                      "songs": len(g["paths"]), "source": "names", "note": g["folder"]})
                found = sum(p["songs"] for p in proposals)
                self._fixes_progress.emit({"done": len(rows), "found": found})
                return
            having = "MAX(year) <= 0" if kind == "year" else "COUNT(*) > 1 AND MAX(track_no) = 0"
            albums = health._albums(db, having)
            self._fixes_progress.emit({"total": len(albums)})
            for done, album in enumerate(albums, start=1):
                if self._fixes_stop.is_set():
                    break
                name = album.get("album") or ""
                artist = album.get("album_artist") or ""
                artist = "" if artist == health.UNKNOWN_ARTIST else artist
                self._fixes_progress.emit({"current": name})
                songs = [t for t in db.album_tracks(album["album_key"]) if not remote.is_remote(t["path"])]
                base = {"kind": kind, "key": album["album_key"], "title": name, "artist": artist, "songs": len(songs)}
                if not songs:
                    pass
                elif kind == "year":
                    year, source, note = tagfixes.year_from_names([t["path"] for t in songs]), "names", ""
                    if not year:
                        hit = looked_up(tagfixes.year_online, artist, name, search)
                        if hit and hit[0]:
                            year, source, note = int(hit[0]), "MusicBrainz", hit[1]
                    if year:
                        proposals.append({**base, "year": year, "source": source, "note": note})
                else:
                    tracks, source, note = tagfixes.numbers_from_names(songs), "names", ""
                    if not tracks:
                        hit = looked_up(tagfixes.numbers_online, artist, name, songs, search, release)
                        if hit and hit[0]:
                            tracks, source, note = hit[0], "MusicBrainz", hit[1]
                    if tracks:
                        proposals.append({**base, "tracks": tracks, "source": source, "note": note})
                found = len(proposals)
                self._fixes_progress.emit({"done": done, "found": found})
        except Exception:  # noqa: BLE001
            logger.exception("Finding tag fixes failed")
        finally:
            db.close()
            self._fixes_progress.emit({"busy": False, "current": "", "proposals": proposals, "finished": True})

    def _acoustid_key(self):
        from .core import acoustid
        prefs = QSettings("hallucinate", "hallucinate")
        if not acoustid.APP_KEY or not prefs.value("sources/acoustid", False, bool):
            return None  # (switched off: Settings → Online & privacy)
        return acoustid.key_in_use(str(prefs.value("sources/acoustidKey", "") or ""))

    @Slot(str, object)
    def _fingerprint(self, path, answer):
        if self._fingerprinter is None:
            from .analysis import Analyser
            self._fingerprinter = Analyser(self)
        self._fingerprinter.submit(path, "fingerprint", answer.put)

    def _identify(self, paths, key, lookup=None):
        """What AcoustID says each song is (`paths`, or every song Library health would identify), from its
        sound: a proposal per song it knows, to review and save like the other fixes."""
        import queue

        from .core import acoustid

        lookup = lookup or acoustid.lookup
        db = Database(self._db_path)
        proposals, problem = [], ""
        try:
            if key is None:
                problem = "off"
                return
            if not key:
                problem = "key"
                return
            if net.is_offline():
                problem = "offline"
                return
            if paths:
                rows = [r for r in (db.track_by_path(p) for p in paths) if r]
            else:
                rows = health.unidentified(db)
            rows = [r for r in rows if not remote.is_remote(r["path"]) and not r.get("file")
                    and os.path.isfile(r["path"])]
            self._fixes_progress.emit({"total": len(rows)})
            failures = 0
            for done, row in enumerate(rows, start=1):
                if self._fixes_stop.is_set():
                    break
                path = row["path"]
                self._fixes_progress.emit({"current": os.path.basename(path)})
                answer = queue.Queue()
                self._fingerprint_ask.emit(path, answer)
                got, waited = None, 0.0
                while not self._fixes_stop.is_set() and waited < 180:  # (Stop doesn't wait for the song)
                    try:
                        got = answer.get(timeout=0.5)
                        break
                    except queue.Empty:
                        waited += 0.5
                if got and got.get("fingerprint") and not self._fixes_stop.is_set():
                    try:
                        found = acoustid.candidates(lookup(key, got["fingerprint"], row.get("duration") or 0),
                                                    "" if row.get("album") == health.UNKNOWN_ALBUM else row.get("album") or "",
                                                    float(row.get("duration") or 0))
                        failures = 0
                    except acoustid.AcoustIDError as exc:
                        logger.info("AcoustID refused: %s", exc)
                        problem = "refused" if exc.code in (3, 4, 5) else "error"  # (3-5: the key)
                        if problem == "refused":
                            break
                        found = []
                    except (OSError, ValueError) as exc:
                        logger.info("AcoustID lookup failed: %s", exc)
                        failures += 1
                        found = []
                        if failures >= 5:  # (the service can't be reached: no use going on)
                            problem = "network"
                            break
                    if found:
                        best = found[0]
                        proposals.append({
                            "kind": "identify", "key": path, "paths": [path], "songs": 1, "source": "AcoustID",
                            "title": best["title"], "artist": best["artist"], "album": best["album"],
                            "album_artist": best["album_artist"], "year": best["year"], "track_no": best["track_no"],
                            "disc_no": best["disc_no"] if best["discs"] > 1 else 0, "score": best["score"],
                            "note": os.path.basename(path),
                            "was": " — ".join(x for x in (row.get("title"), row.get("artist")) if x)})
                self._fixes_progress.emit({"done": done, "found": len(proposals)})
        except Exception:  # noqa: BLE001
            logger.exception("Identifying songs failed")
        finally:
            db.close()
            self._fixes_progress.emit({"busy": False, "current": "", "proposals": proposals, "finished": True,
                                       "problem": problem})

    @Slot(object)
    def _apply_fixes_progress(self, update):
        if "saved" in update:  # writing the kept ones: one more done
            self._fix_saving.update(done=update["saved"], busy=not update.get("over", False))
            self.fixesChanged.emit()
            now = time.monotonic()
            if update.get("over") or now - self._save_refreshed > 5:
                self._save_refreshed = now
                self.changed.emit()  # the health counts follow as it goes
            return
        finished = update.pop("finished", False)
        self._fixes.update(update)
        self.fixesChanged.emit()
        if not finished:
            return
        f = self._fixes
        stopped = f["done"] < f["total"]
        problem = f.pop("problem", "")
        if f["kind"] == "identify":
            text = {
                "off": translate("MetaEdit", "Identifying songs by their sound is switched off: Settings → Online & privacy"),
                "key": translate("MetaEdit", "AcoustID needs an application key: Settings → Online & privacy"),
                "offline": translate("MetaEdit", "Offline mode is on, so songs can't be identified"),
                "refused": translate("MetaEdit", "AcoustID didn't accept the application key: Settings → Online & privacy"),
                "network": translate("MetaEdit", "AcoustID couldn't be reached. Check your connection."),
            }.get(problem) or fill(translate("MetaEdit", "Identified %1 of %2 songs by their sound. Check them, then save."),
                                   f["found"], f["done"])
        elif f["kind"] == "untagged":
            text = fill(translate("MetaEdit", "Found a likely artist or album for %1 of %2 songs. Check them, then save."),
                        f["found"], f["total"])
        elif f["kind"] == "year":
            text = fill(translate("MetaEdit", "Found years for %1 of %2 albums (stopped early). Check them, then save.")
                        if stopped else translate("MetaEdit", "Found years for %1 of %2 albums. Check them, then save."),
                        f["found"], f["done"])
        else:
            text = fill(translate("MetaEdit", "Found track numbers for %1 of %2 albums (stopped early). Check them, then save.")
                        if stopped else translate("MetaEdit", "Found track numbers for %1 of %2 albums. Check them, then save."),
                        f["found"], f["done"])
        self.fixesFinished.emit(text)

    @Slot("QVariantList")
    def saveFixes(self, items):
        """Write the kept suggestions (fixProposals' entries, edited): only what's still missing is written, so
        anything you've set since the lookup stays."""
        items = [dict(i) for i in items if i and i.get("kind") in self.FIX_KINDS]
        kind = items[0]["kind"] if items else self._fixes["kind"]

        def write(db, total, pairs):
            try:
                result = self._save_each(db, pairs)
            except Exception as exc:  # noqa: BLE001 - one album that can't be written doesn't stop the rest
                logger.warning("Could not save a suggested tag: %s", exc)
                result = {"saved": 0, "errors": [str(exc)]}
            total["saved"] += result["saved"]
            total["errors"] += result["errors"]

        def save_all(db, rows):
            total = {"kind": "tags", "saved": 0, "errors": []}
            done = 0
            try:
                for item in rows:
                    if self._fix_save_stop.is_set():
                        break
                    if item["kind"] == "year":
                        text = str(item.get("year") or "").strip()
                        year = int(text) if text.isdigit() else 0
                        tracks = db.album_tracks(str(item["key"]))
                        if 1000 <= year <= 9999 and tracks and all((t.get("year") or 0) <= 0 for t in tracks):
                            write(db, total, [(t["path"], {"year": str(year)}) for t in tracks if not remote.is_remote(t["path"])])
                    elif item["kind"] == "numbers":
                        tracks = db.album_tracks(str(item["key"]))
                        if tracks and all(not t.get("track_no") for t in tracks):
                            mine, pairs = {t["path"] for t in tracks}, []
                            for t in item.get("tracks") or []:
                                if t.get("path") in mine and int(t.get("track_no") or 0) > 0:
                                    fields = {"track_no": str(int(t["track_no"]))}
                                    if int(t.get("disc_no") or 0) > 0:
                                        fields["disc_no"] = str(int(t["disc_no"]))
                                    pairs.append((t["path"], fields))
                            write(db, total, pairs)  # (the album's songs read back together)
                    elif item["kind"] == "identify":
                        pairs = []
                        for path in item.get("paths") or []:
                            if not db.track_by_path(path):
                                continue  # (gone since it was looked up)
                            fields = {k: str(item.get(k) or "").strip() for k in ("title", "artist", "album", "album_artist")}
                            fields = {k: v for k, v in fields.items() if v}
                            for k in ("year", "track_no", "disc_no"):
                                n = int(item.get(k) or 0)
                                if n > 0:
                                    fields[k] = str(n)
                            if fields.get("title"):
                                pairs.append((path, fields))
                        write(db, total, pairs)
                    else:
                        artist = str(item.get("artist") or "").strip() if item.get("fill_artist") else ""
                        album = str(item.get("album") or "").strip() if item.get("fill_album") else ""
                        pairs = []
                        for path in item.get("paths") or []:
                            row = db.track_by_path(path)
                            if not row:
                                continue
                            fields = {}
                            if artist and row.get("artist") == health.UNKNOWN_ARTIST:
                                fields["artist"] = artist
                            if album and row.get("album") == health.UNKNOWN_ALBUM:
                                fields["album"] = album
                            if fields:
                                pairs.append((path, fields))
                        write(db, total, pairs)
                    done += 1
                    self._fixes_progress.emit({"saved": done})
            finally:
                self._fixes_progress.emit({"saved": done, "over": True})
            return total

        self._fixes["proposals"] = []
        if items:
            self._fix_save_stop.clear()
            self._save_refreshed = time.monotonic()
            self._fix_saving = {"kind": kind, "busy": True, "done": 0, "total": len(items)}
            self._run(save_all, items)
        self.fixesChanged.emit()

    @Slot(str, str)
    def renameGenre(self, old, new):
        """Rename a genre in every song that has it, wherever it is in their list. A name already in use
        merges the two; an empty one takes the genre off those songs."""
        from .core import genre_views
        from .core import genres as genre_names

        def rename_all(db):
            changes = {}
            for t in genre_views.tracks(db, old):
                if not os.path.isfile(t["path"]):  # songs from a server or a CUE sheet: their tags aren't ours
                    continue
                text = genre_names.rename(t["genre"], old, new)
                if text != t["genre"]:
                    changes.setdefault(text, []).append(t["path"])
            total = {"kind": "tags", "saved": 0, "errors": []}
            for text, paths in changes.items():
                result = self._save_tags(db, paths, {"genre": text})
                total["saved"] += result["saved"]
                total["errors"] += result["errors"]
            return total

        if old.strip():
            self._run(rename_all)

    def shutdown(self):
        self._organize_stop.set()
        self._covers_stop.set()
        self._genres_stop.set()
        self._save_stop.set()
        self._fixes_stop.set()
        self._fix_save_stop.set()
        if self._fingerprinter is not None:
            self._fingerprinter.shutdown()
        if self._fixes_thread is not None:
            self._fixes_thread.join(timeout=2)
        if self._covers_thread is not None:
            self._covers_thread.join(timeout=2)
        if self._genres_thread is not None:
            self._genres_thread.join(timeout=2)
        self._lookup.close()
        self._reader.close()
