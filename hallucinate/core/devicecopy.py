"""Copy songs to a USB drive, an SD card or any folder, for a car stereo or a portable player, with a playlist file
(M3U8, paths relative to it) beside them.

Files are laid out as Artist/Album/NN Title.ext, with names any drive takes (FAT32 and exFAT refuse some
characters, and Windows some names). A file already there at the same size is left as it is, so copying the same
playlist again only adds what's new. Each file is copied under a temporary name first and renamed once whole, so
a drive pulled half-way never holds a cut-off song under its real name."""
import errno
import os
import re
import shutil

from . import cue
from .i18n import fill, translate
from .playlist_files import write_m3u

_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
MAX_PART = 100  # characters in one folder or file name (drives allow 255, players often less)
CHUNK = 1 << 20


def safe_name(name, fallback="_"):
    """`name` as a single folder or file name any drive takes."""
    name = _BAD.sub("_", str(name or "")).strip().rstrip(". ").lstrip(". ")
    name = name[:MAX_PART].rstrip(". ") or fallback
    if name.split(".")[0].upper() in _RESERVED:
        name = "_" + name
    return name


def plan(tracks):
    """[(source path, relative destination)] for the songs that can be copied: files on this computer (not songs
    on a music server or streams, nor a song cut from a bigger file by a CUE sheet). The same file twice is copied
    once; two songs that would get the same name are told apart."""
    out, seen, taken = [], set(), set()
    for t in tracks:
        src = t.get("path") or ""
        if not src or "://" in src or cue.is_virtual(src) or src in seen or not os.path.isfile(src):
            continue
        seen.add(src)
        artist = safe_name(t.get("album_artist") or t.get("artist"), translate("DeviceCopy", "Unknown artist"))
        album = safe_name(t.get("album"), translate("DeviceCopy", "Unknown album"))
        ext = os.path.splitext(src)[1].lower()
        title = t.get("title") or os.path.splitext(os.path.basename(src))[0]
        no = int(t.get("track_no") or 0)
        stem = safe_name((f"{no:02d} " if no > 0 else "") + str(title))[:MAX_PART - len(ext)]
        rel = os.path.join(artist, album, stem + ext)
        n = 2
        while rel.casefold() in taken:  # (drives are often case-insensitive)
            rel = os.path.join(artist, album, f"{stem} ({n}){ext}")
            n += 1
        taken.add(rel.casefold())
        out.append((src, rel))
    return out


def _same(src, dst):
    try:
        return os.path.getsize(dst) == os.path.getsize(src)
    except OSError:
        return False


def copy(tracks, dest, playlist_name="", progress=None, stop=None):
    """Copy `tracks` into the folder `dest` and write `playlist_name`.m3u8 there (none when it's "").
    progress(done, total) is called after each song; stop() → True ends it between songs (and inside a big
    one). Returns {"copied", "skipped" (already there), "failed", "left_out" (can't be copied), "playlist"}.
    Raises OSError when `dest` isn't a folder that can be written or hasn't room for what's to copy."""
    dest = os.path.abspath(dest)
    if not os.path.isdir(dest) or not os.access(dest, os.W_OK):
        raise OSError(errno.EACCES, translate("DeviceCopy", "That folder can't be written to"))
    jobs = plan(tracks)
    need = sum(os.path.getsize(s) for s, r in jobs if not _same(s, os.path.join(dest, r)))
    free = shutil.disk_usage(dest).free
    if need > free:
        raise OSError(errno.ENOSPC, fill(translate("DeviceCopy", "There isn't room there: %1 MB more is needed"),
                                         f"{(need - free) / 1e6:,.0f}"))
    result = {"copied": 0, "skipped": 0, "failed": 0, "left_out": len([t for t in tracks if t.get("path")]) - len(jobs),
              "playlist": ""}
    done_paths = {}
    for i, (src, rel) in enumerate(jobs):
        if stop is not None and stop():
            break
        target = os.path.join(dest, rel)
        if _same(src, target):
            result["skipped"] += 1
            done_paths[src] = target
        else:
            tmp = os.path.join(os.path.dirname(target), "." + os.path.basename(target) + ".part")
            try:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(src, "rb") as fin, open(tmp, "wb") as fout:
                    while True:
                        if stop is not None and stop():
                            raise InterruptedError
                        chunk = fin.read(CHUNK)
                        if not chunk:
                            break
                        fout.write(chunk)
                    fout.flush()
                    os.fsync(fout.fileno())
                os.replace(tmp, target)
                result["copied"] += 1
                done_paths[src] = target
            except InterruptedError:
                _remove(tmp)
                break
            except OSError:
                _remove(tmp)
                result["failed"] += 1
        if progress is not None:
            progress(i + 1, len(jobs))
    if playlist_name and done_paths:
        listed = [dict(t, path=done_paths[t["path"]]) for t in tracks if t.get("path") in done_paths]
        name = safe_name(playlist_name, "playlist") + ".m3u8"
        path = os.path.join(dest, name)
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(write_m3u(listed, path))
            result["playlist"] = name
        except OSError:
            pass
    return result


def _remove(path):
    try:
        os.unlink(path)
    except OSError:
        pass
