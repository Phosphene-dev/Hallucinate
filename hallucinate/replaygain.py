"""Measure ReplayGain for songs whose files carry no gain tags, an album at a time, in the background.

Like waveforms, decoding and measuring happen in a helper process (analysis.py), so a file FFmpeg gets stuck
on can't freeze the window: the helper is ended and the song counted as failed. Files aren't modified: results go to the database and are used when a file has no tags of its own. Only when
asked (Settings → Sound, after a confirmation) are the measured values written into the files' own tags, so other
players and devices play them at an even volume too (see writeToFiles)."""
import logging
import os
import threading

from PySide6.QtCore import Property, QObject, Signal, Slot

from . import loudness
from .analysis import Analyser
from .core.db import Database
from .core.remote import SQL_LOCAL
from .waveform import _SCALE

logger = logging.getLogger(__name__)


def channel_samples(buf):
    """A QAudioBuffer as float (frames, channels), or None for an unsupported format."""
    import numpy as np

    fmt = buf.format()
    spec = _SCALE.get(fmt.sampleFormat())
    channels = fmt.channelCount()
    if spec is None or channels <= 0:
        return None
    raw = spec[1](np.frombuffer(buf.constData(), dtype=spec[0], count=buf.sampleCount()))
    return raw.reshape(-1, channels)


class ReplayGainAnalyzer(QObject):
    """Queue albums with analyse(); progress is exposed for the UI, results are written to the database."""

    changed = Signal()
    finished = Signal()  # a run (everything queued) completed or was cancelled
    writingChanged = Signal()
    written = Signal(int, int)  # measured values saved into files: how many, and how many couldn't be
    _writeProgress = Signal(int, int)  # (from the writing thread) done, failed
    _writeDone = Signal(int, int)

    def __init__(self, db_path, parent=None):
        super().__init__(parent)
        self._db_path = str(db_path)
        self._db = None
        self._albums = []          # [(album_key, [paths])] still to do
        self._album = None         # (album_key, paths) in progress
        self._results = []         # per path in the current album
        self._index = -1
        self._done_tracks = 0
        self._total_tracks = 0
        self._current = ""
        self._failed = 0
        self._analyser = Analyser(self)
        from PySide6.QtCore import QSettings

        self._settings = QSettings("hallucinate", "hallucinate")
        self._auto = self._settings.value("replaygain/auto", False, bool)
        self._writing = False
        self._write_stop = threading.Event()
        self._write_thread = None
        self._write_done = self._write_failed = self._write_total = 0
        self._writeProgress.connect(self._on_write_progress)
        self._writeDone.connect(self._on_write_done)

    def _conn(self):
        if self._db is None:
            self._db = Database(self._db_path)
        return self._db

    # --- what the UI sees ------------------------------------------------------------------
    @Property(bool, notify=changed)
    def busy(self):
        return self._album is not None or bool(self._albums)

    @Property(int, notify=changed)
    def done(self):
        return self._done_tracks

    @Property(int, notify=changed)
    def total(self):
        return self._total_tracks

    @Property(str, notify=changed)
    def current(self):
        return self._current

    @Property(int, notify=changed)
    def failed(self):
        return self._failed

    @Property(bool, notify=changed)
    def auto(self):
        """Measure new music by itself after a scan adds or changes songs."""
        return self._auto

    @Slot(bool)
    def setAuto(self, on):
        self._auto = bool(on)
        self._settings.setValue("replaygain/auto", self._auto)
        self.changed.emit()
        if on and not self.busy:
            self.analyseMissing()

    def after_scan(self, stats):
        """A scan finished: with auto on, measure what it added or changed."""
        if self._auto and not self.busy and isinstance(stats, dict) and (stats.get("added") or stats.get("updated")):
            self.analyseMissing()

    @Slot(result=int)
    def missingCount(self):
        """Songs that have no ReplayGain yet (from tags or analysis)."""
        return self._conn().tracks_without_gain()

    # --- writing measured values into the files ---------------------------------------------------------
    @Property(bool, notify=writingChanged)
    def writing(self):
        return self._writing

    @Property(int, notify=writingChanged)
    def writeDone(self):
        return self._write_done

    @Property(int, notify=writingChanged)
    def writeTotal(self):
        return self._write_total

    @Slot(result=int)
    def measuredCount(self):
        """Songs with measured ReplayGain (none in their tags) whose files could have it written into them."""
        return self._conn().conn.execute(
            f"SELECT COUNT(*) FROM tracks WHERE rg_measured=1 AND rg_track IS NOT NULL AND file IS NULL AND {SQL_LOCAL}"
        ).fetchone()[0]

    @Slot()
    def writeToFiles(self):
        """Save the measured values into the songs' own tags (ReplayGain 2.0; R128 for Opus), in the background.
        Only gain tags are written, and only to songs measured here, which had none. The library then treats them
        as the files' own."""
        if self._writing:
            return
        rows = self._conn().conn.execute(
            f"SELECT path, album_key, rg_track, rg_album, rg_peak FROM tracks WHERE rg_measured=1 "
            f"AND rg_track IS NOT NULL AND file IS NULL AND {SQL_LOCAL}").fetchall()
        rows = [tuple(r) for r in rows]
        if not rows:
            self.written.emit(0, 0)
            return
        self._writing = True
        self._write_stop.clear()
        self._write_done = self._write_failed = 0
        self._write_total = len(rows)
        self.writingChanged.emit()
        self._write_thread = threading.Thread(target=self._write_worker, args=(rows,), name="replaygain-write", daemon=True)
        self._write_thread.start()

    @Slot()
    def cancelWriting(self):
        self._write_stop.set()

    def _write_worker(self, rows):
        from .core import tagedit

        album_peak = {}
        for _path, key, _t, album, peak in rows:
            if album is not None and peak is not None:
                album_peak[key] = max(album_peak.get(key, 0.0), peak)
        done = failed = 0
        db = None
        try:
            db = Database(self._db_path)
            for path, key, track, album, peak in rows:
                if self._write_stop.is_set():
                    break
                try:
                    tagedit.write_replaygain(path, track, peak or 0.0, album, album_peak.get(key))
                    st = os.stat(path)
                    # the tags hold them now: the file's own, as a rescan would read them (and its new date and
                    # size, so the scan doesn't read it again for nothing)
                    db.conn.execute("UPDATE tracks SET rg_measured=0, mtime=?, size=? WHERE path=?",
                                    (st.st_mtime, st.st_size, path))
                    db.commit()
                    done += 1
                except (tagedit.TagWriteError, OSError) as exc:
                    logger.info("Couldn't write ReplayGain into %s: %s", path, exc)
                    failed += 1
                self._writeProgress.emit(done, failed)
        except Exception:  # noqa: BLE001 - the window hears how it ended whatever happens
            logger.exception("Writing ReplayGain into files failed")
        finally:
            if db is not None:
                db.close()
            self._writeDone.emit(done, failed)

    @Slot(int, int)
    def _on_write_progress(self, done, failed):
        self._write_done, self._write_failed = done + failed, failed
        self.writingChanged.emit()

    @Slot(int, int)
    def _on_write_done(self, done, failed):
        self._writing = False
        self.writingChanged.emit()
        self.written.emit(done, failed)

    # --- control -------------------------------------------------------------------------------
    @Slot()
    def analyseMissing(self):
        """Analyse every album that has a song without ReplayGain."""
        self.analyse(self._conn().albums_needing_gain())

    @Slot(str)
    def analyseAlbum(self, album_key):
        db = self._conn()
        paths = [r[0] for r in db.conn.execute(
            f"SELECT path FROM tracks WHERE album_key=? AND file IS NULL AND {SQL_LOCAL} "
            "ORDER BY disc_no, track_no, s_title", (album_key,))]
        if paths:
            self.analyse([(album_key, paths)])

    def analyse(self, albums):
        known = {k for k, _ in self._albums} | ({self._album[0]} if self._album else set())
        fresh = [(k, p) for k, p in albums if k not in known and p]
        if not fresh:
            return
        if not self.busy:
            self._done_tracks = self._total_tracks = self._failed = 0
        self._albums.extend(fresh)
        self._total_tracks += sum(len(p) for _, p in fresh)
        self.changed.emit()
        if self._album is None:
            self._next_album()

    @Slot()
    def cancel(self):
        self._albums.clear()
        self._analyser.cancel()
        self._album = None
        self._current = ""
        self.changed.emit()
        self.finished.emit()

    def shutdown(self):
        self._write_stop.set()  # between files: the one being saved is finished first
        if self._write_thread is not None:
            self._write_thread.join(timeout=30)
        self._albums.clear()
        self._analyser.shutdown()
        self._album = None
        if self._db is not None:
            self._db.close()
            self._db = None

    # --- work ------------------------------------------------------------------------------------
    def _next_album(self):
        if not self._albums:
            self._album = None
            self._current = ""
            self.changed.emit()
            self.finished.emit()
            return
        self._album = self._albums.pop(0)
        self._results = []
        self._index = -1
        self._next_track()

    def _next_track(self):
        key, paths = self._album
        self._index += 1
        if self._index >= len(paths):
            self._finish_album()
            return
        path = paths[self._index]
        self._current = path
        self.changed.emit()
        self._analyser.submit(path, "loudness", lambda result: self._measured(path, result))

    def _measured(self, path, result):
        if self._album is None or path != self._current:
            return  # cancelled meanwhile
        if result is None:
            logger.debug("ReplayGain analysis failed for %s", path)
            self._failed += 1
        self._results.append(None if result is None or result.get("silent") else result)
        self._done_tracks += 1
        self._next_track()

    def _finish_album(self):
        key, paths = self._album
        album = loudness.album_gain(self._results)
        rows = [{"path": p, "track_gain": round(r["gain"], 2), "album_gain": None if album is None else round(album, 2),
                 "peak": round(r["peak"], 6)}
                for p, r in zip(paths, self._results) if r is not None]
        if rows:
            try:
                self._conn().store_loudness(rows)
            except Exception:  # noqa: BLE001
                logger.exception("Could not save ReplayGain for %s", key)
        self._next_album()
