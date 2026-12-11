"""The playlists ListenBrainz makes for you each week (Weekly Jams, Weekly Exploration, Daily Jams) on Discover.

Off until switched on (Settings → Discover), and only while connected to listenbrainz.org (servers of your own
don't make them). The newest of each kind is fetched at most twice a day, and kept in the data folder so the
shelf shows at once; the songs you have play from your library, the others are listed to discover (with the
wishlist, where that's on). Lookups run on a thread of their own, matching on the library's reader."""
import json
import logging
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote

from PySide6.QtCore import Property, QObject, Signal, Slot

from .core import net
from .core.db import fold
from .core.i18n import fill, translate
from .library import _Reader, decorate

logger = logging.getLogger(__name__)

FEATURE = "discoverLbPlaylists"
KEEP_S = 12 * 3600  # asked again after half a day (Daily Jams change daily, the others weekly)
# the kinds shown, in this order: ListenBrainz's own names for them ("source patches")
KINDS = ("weekly-jams", "weekly-exploration", "daily-jams")
NAMES = {"weekly-jams": "Weekly Jams", "weekly-exploration": "Weekly Exploration", "daily-jams": "Daily Jams"}
MAX_TRACKS = 200
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def _ext(playlist):
    return (playlist.get("extension") or {}).get("https://musicbrainz.org/doc/jspf#playlist") or {}


def _kind(playlist):
    """Which of KINDS a playlist is ("" for others): its source patch, else its title."""
    meta = ((_ext(playlist).get("additional_metadata") or {}).get("algorithm_metadata") or {})
    patch = str(meta.get("source_patch") or "")
    if patch in KINDS:
        return patch
    title = str(playlist.get("title") or "").lower()
    for k in KINDS:
        if title.startswith(NAMES[k].lower()):
            return k
    return ""


def _id(playlist):
    m = _UUID.search(str(playlist.get("identifier") or ""))
    return m.group(0) if m else ""


def _text(value, limit=300):
    return str(value or "").strip()[:limit]


def fetch(base, user, token=None, request=None):
    """[{"id", "kind", "title", "date", "url", "tracks": [{"artist", "title", "album"}]}]: the newest playlist of
    each kind ListenBrainz made for `user`."""
    if request is None:
        from .listenbrainz import lb_request as request
    data = request(base, f"/1/user/{quote(user, safe='')}/playlists/createdfor", token, params={"count": 25})
    newest = {}
    for item in (data.get("playlists") or []) if isinstance(data, dict) else []:
        p = (item or {}).get("playlist") or {}
        kind, pid = _kind(p), _id(p)
        if kind and pid and (kind not in newest or str(p.get("date") or "") > newest[kind][1]):
            newest[kind] = (pid, str(p.get("date") or ""))
    out = []
    for kind in KINDS:
        if kind not in newest:
            continue
        pid, date = newest[kind]
        got = request(base, f"/1/playlist/{pid}", token)
        p = (got.get("playlist") or {}) if isinstance(got, dict) else {}
        tracks = []
        for t in (p.get("track") or [])[:MAX_TRACKS]:
            artist, title = _text((t or {}).get("creator")), _text((t or {}).get("title"))
            if artist and title:
                tracks.append({"artist": artist, "title": title, "album": _text(t.get("album"))})
        out.append({"id": pid, "kind": kind, "title": NAMES[kind], "date": date[:10], "tracks": tracks,
                    "url": f"https://listenbrainz.org/playlist/{pid}/"})
    return out


def match(db, playlists):
    """Each playlist's songs found in the library (by artist and title, folded), in its order, and the rest."""
    out = []
    for p in playlists:
        have, missing, seen = [], [], set()
        for t in p["tracks"]:
            row = db.conn.execute("SELECT * FROM tracks WHERE s_artist=? AND s_title=? LIMIT 1",
                                  (fold(t["artist"]), fold(t["title"]))).fetchone()
            if row is not None and row["path"] not in seen:
                seen.add(row["path"])
                have.append(dict(row))
            elif row is None:
                missing.append(dict(t))
        out.append({**p, "songs": have, "missing": missing})
    return out


class ListenBrainzPlaylists(QObject):
    changed = Signal()
    _fetched = Signal(object, str)  # the playlists, or None and what went wrong
    _matched = Signal(object)

    def __init__(self, db_path, data_dir, listenbrainz, player=None, userlib=None, shell=None, parent=None):
        super().__init__(parent)
        self._lb, self._player, self._userlib, self._shell = listenbrainz, player, userlib, shell
        self._reader = _Reader(str(db_path), "lb-playlists")
        self._path = Path(data_dir) / "listenbrainz-playlists.json"
        self._cache = self._load()
        self._mixes, self._songs, self._missing = [], [], []
        self._busy = False
        self._status = ""
        self._wanted = False  # Discover has been opened
        self._closing = False
        self._fetched.connect(self._on_fetched)
        self._matched.connect(self._on_matched)
        if shell is not None:
            shell.featuresChanged.connect(self._check)
        if listenbrainz is not None:
            listenbrainz.connectionChanged.connect(self._check)

    def _load(self):
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) and isinstance(data.get("playlists"), list) else {}
        except (OSError, ValueError):
            return {}

    def _save(self):
        try:
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._cache), encoding="utf-8")
            tmp.replace(self._path)
        except OSError as exc:
            logger.info("Couldn't keep the ListenBrainz playlists: %s", exc)

    # --- state ---------------------------------------------------------------------------------------------
    def _available(self):
        lb = self._lb
        return bool(lb is not None and lb.connected and not lb.server)

    def _feature(self):
        return self._shell is None or self._shell.featureOn(FEATURE)

    @Property(bool, notify=changed)
    def on(self):
        """Switched on, and connected to listenbrainz.org."""
        return self._feature() and self._available()

    @Property(bool, notify=changed)
    def busy(self):
        return self._busy

    @Property(str, notify=changed)
    def status(self):
        return self._status

    @Property("QVariantList", notify=changed)
    def mixes(self):
        """[{"title", "subtitle", "note", "arts", "count", "minutes", "url"}], as Discover's daily mixes."""
        return self._mixes

    # --- asking ---------------------------------------------------------------------------------------------
    @Slot()
    def open(self):
        """Discover was opened: show what's kept, and ask again when it's old."""
        self._wanted = True
        self._check()

    @Slot()
    def refresh(self):
        self._check(force=True)

    def _check(self, force=False):
        if self._closing or not self._wanted:
            return
        if not self.on:
            self._mixes, self._songs, self._missing = [], [], []
            self.changed.emit()
            return
        user = self._lb.username
        cached = self._cache.get("user") == user
        if cached and not self._mixes:
            self._rematch()
        old = not cached or time.time() - float(self._cache.get("fetched") or 0) > KEEP_S
        if (force or old) and not self._busy and not net.is_offline():
            self._busy, self._status = True, ""
            self.changed.emit()
            base, token = self._lb.base, self._lb.token

            def run():
                try:
                    found, error = fetch(base, user, token), ""
                except Exception as exc:  # noqa: BLE001 - said on the shelf, never the window's problem
                    found, error = None, str(exc) or type(exc).__name__
                if not self._closing:
                    self._fetched.emit({"user": user, "playlists": found}, error)

            threading.Thread(target=run, name="lb-playlists", daemon=True).start()

    @Slot(object, str)
    def _on_fetched(self, got, error):
        self._busy = False
        if error:
            logger.info("Couldn't fetch the ListenBrainz playlists: %s", error)
            self._status = error  # (already says what: "Couldn't reach ListenBrainz: …", say)
            self.changed.emit()
            return
        self._cache = {"user": got["user"], "fetched": time.time(), "playlists": got["playlists"]}
        self._save()
        self._rematch()

    def _rematch(self):
        playlists = [p for p in self._cache.get("playlists") or [] if isinstance(p, dict) and p.get("tracks") is not None]

        def work(db):
            try:
                self._matched.emit(match(db, playlists))
            except Exception:  # noqa: BLE001
                logger.exception("Matching the ListenBrainz playlists failed")

        if not self._closing:
            self._reader.submit(work)

    @Slot()
    def libraryChanged(self):
        """New songs may be in the playlists now."""
        if self._wanted and self.on and self._cache.get("playlists"):
            self._rematch()

    @Slot(object)
    def _on_matched(self, found):
        if self._closing:
            return
        self._songs = [decorate(p["songs"]) for p in found]
        self._missing = [p["missing"] for p in found]
        mixes = []
        for p, songs in zip(found, self._songs):
            arts = []
            for s in songs:
                if s.get("artUrl") and s["artUrl"] not in arts:
                    arts.append(s["artUrl"])
                if len(arts) >= 4:
                    break
            total = len(songs) + len(p["missing"])
            mixes.append({"title": p["title"], "url": p["url"], "date": p.get("date") or "", "arts": arts,
                          "count": len(songs),
                          "minutes": round(sum(s.get("duration") or 0 for s in songs) / 60),
                          "subtitle": fill(translate("Discover", "From ListenBrainz, %1"), p.get("date") or ""),
                          "note": translate("Discover", "%1 of %n song(s) in your library", None, total)
                          .replace("%1", str(len(songs)))})
        self._mixes = mixes
        self._status = ""
        self.changed.emit()

    # --- playing (as Discover's daily mixes) --------------------------------------------------------------
    def _mix(self, i):
        return list(self._songs[i]) if 0 <= i < len(self._songs) else []

    @Slot(int, result="QVariantList")
    def mixSongs(self, i):
        return self._mix(i)

    @Slot(int, result="QVariantList")
    def missingSongs(self, i):
        """The playlist's songs that aren't in the library: [{"artist", "title", "album"}]."""
        return list(self._missing[i]) if 0 <= i < len(self._missing) else []

    @Slot(int, bool)
    def playMix(self, i, shuffle=False):
        songs = self._mix(i)
        if songs and self._player is not None:
            self._player.setShuffle(bool(shuffle))
            self._player.playList(songs, 0)

    @Slot(int, int)
    def playMixFrom(self, i, start):
        songs = self._mix(i)
        if songs and self._player is not None:
            self._player.setShuffle(False)
            self._player.playList(songs, max(0, min(int(start), len(songs) - 1)))

    @Slot(int)
    def queueMix(self, i):
        songs = self._mix(i)
        if songs and self._player is not None:
            self._player.enqueueAll(songs)

    @Slot(int, result=int)
    def saveMix(self, i):
        """The songs you have as a playlist of your own; its id, or -1."""
        songs = self._mix(i)
        if not songs or self._userlib is None:
            return -1
        name = fill(translate("Discover", "%1 (%2)"), self._mixes[i]["title"], self._mixes[i]["date"])
        pid = self._userlib.createPlaylist(name)
        if pid >= 0:
            self._userlib._write(lambda db, p, ps: db.playlist_add(p, ps), pid, [s["path"] for s in songs],
                                 reload_playlist=True)
        return pid

    @Slot()
    def forget(self):
        """Forget what's kept (Settings → Online & privacy → forget)."""
        self._cache = {}
        try:
            self._path.unlink()
        except OSError:
            pass
        self._mixes, self._songs, self._missing = [], [], []
        self.changed.emit()

    def shutdown(self):
        self._closing = True
        self._reader.close()
