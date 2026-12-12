"""Write tags and cover art back to audio files (FLAC, MP3, Ogg/Opus, M4A, WAV/AIFF, APE/WMA)."""
import base64
import functools
import os
import threading
import time
import uuid

import mutagen
from mutagen import id3
from mutagen.flac import FLAC, Picture
from mutagen.mp4 import MP4, MP4Cover

from . import cue
from .i18n import fill, translate

FIELDS = ("title", "artist", "album_artist", "album", "track_no", "disc_no", "year", "genre",
          "composer", "work", "movement", "bpm", "music_key")

_ID3 = {
    "title": id3.TIT2, "artist": id3.TPE1, "album_artist": id3.TPE2, "album": id3.TALB,
    "track_no": id3.TRCK, "disc_no": id3.TPOS, "year": id3.TDRC, "genre": id3.TCON,
    "composer": id3.TCOM, "movement": id3.MVNM, "bpm": id3.TBPM, "music_key": id3.TKEY,
}
_VORBIS = {
    "title": "title", "artist": "artist", "album_artist": "albumartist", "album": "album",
    "track_no": "tracknumber", "disc_no": "discnumber", "year": "date", "genre": "genre",
    "composer": "composer", "work": "work", "movement": "movementname", "bpm": "bpm", "music_key": "initialkey",
}
# Other spellings other programs use, which reading also accepts (see tags.KEYS): gone whenever the field is
# written, so clearing the album artist or the year doesn't leave an old "ALBUM ARTIST" or "YEAR" to come back
_VORBIS_ALSO = {"album_artist": ("album_artist", "album artist"), "year": ("year",), "music_key": ("key",)}
_MP4 = {
    "title": "\xa9nam", "artist": "\xa9ART", "album_artist": "aART", "album": "\xa9alb",
    "year": "\xa9day", "genre": "\xa9gen",
    "composer": "\xa9wrt", "work": "\xa9wrk", "movement": "\xa9mvn",
}
_MP4_KEY = "----:com.apple.iTunes:initialkey"
_APE = {
    "title": "Title", "artist": "Artist", "album_artist": "Album Artist", "album": "Album",
    "track_no": "Track", "disc_no": "Disc", "year": "Year", "genre": "Genre",
    "composer": "Composer", "work": "Work", "movement": "MovementName", "bpm": "BPM", "music_key": "InitialKey",
}
_ASF = {
    "title": "Title", "artist": "Author", "album_artist": "WM/AlbumArtist", "album": "WM/AlbumTitle",
    "track_no": "WM/TrackNumber", "disc_no": "WM/PartOfSet", "year": "WM/Year", "genre": "WM/Genre",
    "composer": "WM/Composer", "bpm": "WM/BeatsPerMinute", "music_key": "WM/InitialKey",
}


class TagWriteError(Exception):
    pass


# Tags are written from more than one thread (the tag editor, ratings): one at a time, so two saves of the same
# song can't each start from the old file and the second undo the first.
_write_lock = threading.RLock()
# Told (path, stat before, stat after) when a song is rewritten with new tags: the audio is the same, so what was
# worked out from it (waveforms, loudness) moves to the new file instead of being worked out again.
_rewritten = []


def on_rewritten(listener):
    _rewritten.append(listener)


def forget_rewritten(listener):
    if listener in _rewritten:
        _rewritten.remove(listener)


def _one_at_a_time(fn):
    @functools.wraps(fn)
    def locked(*args, **kwargs):
        with _write_lock:
            return fn(*args, **kwargs)
    return locked


def _clean(fields):
    out = {}
    for k in FIELDS:
        if k in fields and fields[k] is not None:
            v = str(fields[k]).strip()
            out[k] = "" if v == "0" and k in ("track_no", "disc_no", "year", "bpm") else v
    return out


def _writable(path):
    if "://" in path:
        raise TagWriteError(translate("TagEdit", "This song is on a music server: change its tags there"))
    if cue.is_virtual(path):
        raise TagWriteError(translate("TagEdit", "This song comes from a CUE sheet; edit the .cue file instead"))
    if not os.path.isfile(path):
        raise TagWriteError(translate("TagEdit", "File not found"))
    if not os.access(path, os.W_OK):
        raise TagWriteError(translate("TagEdit", "File is read-only"))


def _open(path):
    try:
        f = mutagen.File(path)
    except Exception as exc:  # noqa: BLE001
        raise TagWriteError(fill(translate("TagEdit", "Cannot read file: %1"), exc)) from exc
    if f is None:
        raise TagWriteError(translate("TagEdit", "Unsupported file type"))
    return f


def _kind(f):
    name = type(f).__name__
    if isinstance(f, (FLAC,)) or name in ("OggVorbis", "OggOpus", "OggFlac", "OggSpeex", "OggTheora"):
        return "vorbis"
    if isinstance(f, MP4):
        return "mp4"
    if name in ("MP3", "MP2", "WAVE", "AIFF", "TrueAudio", "DSF", "DSDIFF") or isinstance(f.tags, id3.ID3):
        return "id3"
    if name == "ASF":
        return "asf"
    if name in ("APEv2File", "WavPack", "Musepack", "MonkeysAudio", "OptimFROG"):
        return "ape"
    return None


_written_dirs = {}  # folder -> when Hallucinate last wrote a song's tags in it (see written_recently)
_written_lock = threading.Lock()


def _note_writing(path):
    with _written_lock:
        _written_dirs[os.path.dirname(os.path.abspath(path))] = time.monotonic()


def note_writing(path):
    """Hallucinate itself is about to change `path`'s folder (a tag save, a file moved there): the folder watcher
    can leave it be for a moment."""
    _note_writing(path)


def written_recently(folder, within=10.0):
    """Whether Hallucinate itself wrote tags in `folder` in the last `within` seconds: its own saves (and their
    temporary copies) change the folder, and the library needn't scan it again for that."""
    with _written_lock:
        when = _written_dirs.get(os.path.abspath(folder))
    return when is not None and time.monotonic() - when < within


class _WontFit(Exception):
    pass


def _keep_in_place(info):
    """mutagen's padding choice: keep the file's size (the new tags fit in the room it keeps for them), or stop
    before anything is written."""
    if info.padding < 0:
        raise _WontFit
    return info.padding


def _save_in_place(f, path):
    """Rewrite only the tags' own space, when the new tags fit in it (the usual case: files keep room for
    tags). The audio isn't moved or touched, so nothing needs copying. False when they don't fit: then nothing
    was written."""
    from mutagen.flac import FLAC
    from mutagen.mp3 import MP3
    from mutagen.mp4 import MP4

    if not isinstance(f, (FLAC, MP3, MP4)) or (isinstance(f, MP3) and f.tags is None):
        return False
    try:
        f.save(path, padding=_keep_in_place)
    except _WontFit:
        return False
    return True


def _save_safely(f, path):
    """Save `f`'s tags without risking the song. When they fit in the room the file keeps for tags, only that
    room is rewritten. Otherwise the file has to grow, and mutagen would move the audio along inside it: a
    crash, a full disk or a pulled drive half-way would leave it damaged, so that is done in a copy next to it,
    which then replaces it."""
    import os
    import shutil

    path = os.fspath(path)
    before = os.stat(path)
    _note_writing(path)
    if not _save_in_place(f, path):
        folder, name = os.path.split(path)
        tmp = os.path.join(folder, f".{name}.{uuid.uuid4().hex[:8]}.hallucinate-tmp")
        try:
            shutil.copy2(path, tmp)
            f.save(tmp)
            with open(tmp, "rb+") as written:
                os.fsync(written.fileno())
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        finally:
            _note_writing(path)
    after = os.stat(path)
    for listener in list(_rewritten):
        try:
            listener(path, before, after)
        except Exception:  # noqa: BLE001 - a cache that can't follow is only worked out again
            pass


@_one_at_a_time
def write_tags(path, fields):
    """Write the given fields ("" removes a tag). Raises TagWriteError."""
    path = os.fspath(path)
    fields = _clean(fields)
    _writable(path)
    f = _open(path)
    kind = _kind(f)
    if kind is None:
        raise TagWriteError(fill(translate("TagEdit", "Tag writing is not supported for %1"), type(f).__name__))
    try:
        if f.tags is None:
            f.add_tags()
    except Exception:  # noqa: BLE001 - APE and friends create tags on save
        pass
    try:
        {"id3": _w_id3, "vorbis": _w_vorbis, "mp4": _w_mp4, "asf": _w_asf, "ape": _w_ape}[kind](f, fields)
        _save_safely(f, path)
    except TagWriteError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise TagWriteError(fill(translate("TagEdit", "Could not write tags: %1"), exc)) from exc


def _values(k, v):
    """A field's values: an album's genres are written as separate values (main one first)."""
    if k == "genre":
        from . import genres

        return genres.split(v)
    return [v]


def _w_id3(f, fields):
    for k, v in fields.items():
        if k == "work":  # as Picard writes it (TIT1 is the grouping)
            f.tags.delall("TXXX:WORK")
            if v:
                f.tags.add(id3.TXXX(encoding=3, desc="WORK", text=[v]))
            continue
        frame = _ID3[k]
        f.tags.delall(frame.__name__)
        if v:
            f.tags.add(frame(encoding=3, text=_values(k, v)))


def _w_vorbis(f, fields):
    for k, v in fields.items():
        key = _VORBIS[k]
        for other in _VORBIS_ALSO.get(k, ()):
            if other in f.tags:
                del f.tags[other]
        if v:
            f.tags[key] = _values(k, v)
        elif key in f.tags:
            del f.tags[key]


def _w_mp4(f, fields):
    tags = f.tags
    for k, v in fields.items():
        if k in ("track_no", "disc_no"):
            key = "trkn" if k == "track_no" else "disk"
            n = int(v.split("/")[0]) if v.split("/")[0].isdigit() else 0
            total = tags.get(key, [(0, 0)])[0][1] if tags.get(key) else 0
            if n:
                tags[key] = [(n, total)]
            else:
                tags.pop(key, None)
        elif k == "bpm":
            if v.isdigit() and int(v):
                tags["tmpo"] = [int(v)]
            else:
                tags.pop("tmpo", None)
        elif k == "music_key":
            if v:
                from mutagen.mp4 import MP4FreeForm

                tags[_MP4_KEY] = [MP4FreeForm(v.encode("utf-8"))]
            else:
                tags.pop(_MP4_KEY, None)
        elif v:
            tags[_MP4[k]] = _values(k, v)
        else:
            tags.pop(_MP4[k], None)


def _w_asf(f, fields):
    for k, v in fields.items():
        if k not in _ASF:  # (WMA has no field for a work or movement)
            continue
        if v:
            f.tags[_ASF[k]] = _values(k, v)
        elif _ASF[k] in f.tags:  # ASF tags have no pop(key, default)
            del f.tags[_ASF[k]]


def _w_ape(f, fields):
    for k, v in fields.items():
        if v:
            values = _values(k, v)
            f.tags[_APE[k]] = values if len(values) > 1 else v
        elif _APE[k] in f.tags:
            del f.tags[_APE[k]]


def _mime(data):
    return "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"


@_one_at_a_time
def embed_cover(path, data):
    """Replace the front cover embedded in the file."""
    path = os.fspath(path)
    _writable(path)
    f = _open(path)
    kind = _kind(f)
    mime = _mime(data)
    try:
        if kind == "id3":
            if f.tags is None:
                f.add_tags()
            f.tags.delall("APIC")
            f.tags.add(id3.APIC(encoding=3, mime=mime, type=3, desc="Cover", data=data))
        elif isinstance(f, FLAC):
            pic = Picture()
            pic.type, pic.mime, pic.data = 3, mime, data
            f.clear_pictures()
            f.add_picture(pic)
        elif kind == "vorbis":
            pic = Picture()
            pic.type, pic.mime, pic.data = 3, mime, data
            f["metadata_block_picture"] = [base64.b64encode(pic.write()).decode("ascii")]
        elif kind == "mp4":
            fmt = MP4Cover.FORMAT_PNG if mime == "image/png" else MP4Cover.FORMAT_JPEG
            f.tags["covr"] = [MP4Cover(data, imageformat=fmt)]
        else:
            raise TagWriteError(fill(translate("TagEdit", "Embedding cover art is not supported for %1"), type(f).__name__))
        _save_safely(f, path)
    except TagWriteError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise TagWriteError(fill(translate("TagEdit", "Could not embed cover: %1"), exc)) from exc


# Star ratings in the tags other players read: ID3 POPM (Windows Media Player's steps, which MusicBee, foobar2000
# and Explorer understand), Vorbis/APE RATING (1-5, foobar2000) with FMPS_RATING (0-1, Strawberry, Quod Libet),
# MP4 FMPS_Rating, and WMA's WM/SharedUserRating.
POPM_EMAIL = "Windows Media Player 9 Series"
_POPM_STEPS = (0, 1, 64, 128, 196, 255)
_WMA_STEPS = (0, 1, 25, 50, 75, 99)
_MP4_FMPS = "----:com.apple.iTunes:FMPS_Rating"


@_one_at_a_time
def write_rating(path, stars):
    """Put 1-5 stars in the file's tags; 0 takes the rating out. Raises TagWriteError."""
    stars = max(0, min(5, int(stars)))
    path = os.fspath(path)
    _writable(path)
    f = _open(path)
    kind = _kind(f)
    if kind is None:
        raise TagWriteError(fill(translate("TagEdit", "Ratings can't be saved in %1 files"), type(f).__name__))
    if f.tags is None and type(f).__name__ in ("WAVE", "AIFF"):
        return  # its names are in its own info chunk: an ID3 tag added for the stars would hide them (kept here)
    try:
        if f.tags is None:
            if not stars:
                return  # no tags at all, so no rating to take out
            f.add_tags()
    except Exception:  # noqa: BLE001 - APE and friends create tags on save
        pass
    fraction = f"{stars / 5:.1f}"
    try:
        if kind == "id3":
            plays = [getattr(fr, "count", 0) for fr in f.tags.getall("POPM")]
            f.tags.delall("POPM")
            for key in [k for k in f.tags.keys() if k.lower() == "txxx:fmps_rating"]:
                del f.tags[key]
            if stars:
                f.tags.add(id3.POPM(email=POPM_EMAIL, rating=_POPM_STEPS[stars], count=max(plays, default=0)))
        elif kind == "vorbis":
            for key in ("rating", "fmps_rating"):
                if stars:
                    f.tags[key] = [str(stars) if key == "rating" else fraction]
                elif key in f.tags:
                    del f.tags[key]
        elif kind == "mp4":
            if stars:
                f.tags[_MP4_FMPS] = [fraction.encode("ascii")]
            else:
                f.tags.pop(_MP4_FMPS, None)
        elif kind == "asf":
            if stars:
                f.tags["WM/SharedUserRating"] = [_WMA_STEPS[stars]]
            elif "WM/SharedUserRating" in f.tags:
                del f.tags["WM/SharedUserRating"]
        elif kind == "ape":
            if stars:
                f.tags["Rating"] = str(stars)
            elif "Rating" in f.tags:
                del f.tags["Rating"]
        _save_safely(f, path)
    except TagWriteError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise TagWriteError(fill(translate("TagEdit", "Could not save the rating: %1"), exc)) from exc


R128_OFFSET_DB = 5.0  # Opus's R128 gains aim at -23 LUFS, ReplayGain's at -18: 5 dB quieter


def _rg_text(gain, peak):
    return f"{gain:+.2f} dB", f"{max(0.0, peak):.6f}"


@_one_at_a_time
def write_replaygain(path, track_gain, track_peak, album_gain=None, album_peak=None):
    """Put ReplayGain 2.0 values in the file's tags, as other players read them: REPLAYGAIN_* (ID3 TXXX, Vorbis,
    APE, MP4 freeform, WMA), or R128_*_GAIN for Opus (in 1/256 dB, to -23 LUFS). An album gain of None leaves
    the album's out. Only gain tags are touched. Raises TagWriteError."""
    path = os.fspath(path)
    _writable(path)
    f = _open(path)
    kind = _kind(f)
    if kind is None:
        raise TagWriteError(fill(translate("TagEdit", "Loudness can't be saved in %1 files"), type(f).__name__))
    if f.tags is None and type(f).__name__ in ("WAVE", "AIFF"):
        # its names are in the file's own info chunk, if anywhere: an ID3 tag added beside it would be read first
        # and hide them, so it's left as it is
        raise TagWriteError(translate("TagEdit", "This file has no tags that can hold loudness"))
    values = {"track": _rg_text(track_gain, track_peak)}
    if album_gain is not None:
        values["album"] = _rg_text(album_gain, track_peak if album_peak is None else album_peak)
    try:
        if f.tags is None:
            f.add_tags()
    except Exception:  # noqa: BLE001 - APE and friends create tags on save
        pass
    try:
        opus = type(f).__name__ == "OggOpus"
        for which in ("track", "album"):
            gain_key, peak_key = f"replaygain_{which}_gain", f"replaygain_{which}_peak"
            gain, peak = values.get(which, (None, None))
            if kind == "id3":
                for key in [k for k in f.tags.keys() if k.lower() in ("txxx:" + gain_key, "txxx:" + peak_key)]:
                    del f.tags[key]
                if gain is not None:
                    f.tags.add(id3.TXXX(encoding=3, desc=gain_key.upper(), text=[gain]))
                    f.tags.add(id3.TXXX(encoding=3, desc=peak_key.upper(), text=[peak]))
            elif kind == "vorbis" and opus:
                key = f"r128_{which}_gain"
                for k in (key, gain_key, peak_key):
                    if k in f.tags:
                        del f.tags[k]
                if gain is not None:
                    db = (track_gain if which == "track" else album_gain) - R128_OFFSET_DB
                    f.tags[key] = [str(max(-32768, min(32767, round(db * 256))))]
            elif kind == "vorbis":
                for k in (gain_key, peak_key):
                    if k in f.tags:
                        del f.tags[k]
                if gain is not None:
                    f.tags[gain_key], f.tags[peak_key] = [gain], [peak]
            elif kind == "mp4":
                from mutagen.mp4 import MP4FreeForm

                for k in [k for k in f.tags.keys() if k.lower() in ("----:com.apple.itunes:" + gain_key,
                                                                     "----:com.apple.itunes:" + peak_key)]:
                    del f.tags[k]
                if gain is not None:
                    f.tags["----:com.apple.iTunes:" + gain_key] = [MP4FreeForm(gain.encode("ascii"))]
                    f.tags["----:com.apple.iTunes:" + peak_key] = [MP4FreeForm(peak.encode("ascii"))]
            elif kind in ("ape", "asf"):
                for k in [k for k in list(f.tags.keys()) if str(k).lower() in (gain_key, peak_key)]:
                    del f.tags[k]
                if gain is not None:
                    f.tags[gain_key.upper()], f.tags[peak_key.upper()] = gain, peak
        _save_safely(f, path)
    except TagWriteError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise TagWriteError(fill(translate("TagEdit", "Could not save the loudness: %1"), exc)) from exc
