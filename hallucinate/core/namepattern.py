"""Tags from file names: read title, artist, album and numbers out of songs' file (and folder) names with a pattern
such as "{track} - {artist} - {title}" or "{artist}/{album}/{track} {title}", for files downloaded with good names
and poor tags. plan() works out what each song would get, for a preview; nothing here writes anything.

A pattern is matched against the end of a song's path: each "/" steps up one folder, and the last part is the file
name without its extension. {ignore} matches a part that's thrown away. Underscores in names count as spaces,
unless the pattern itself has one."""
import os
import re

from . import cue, remote

TOKENS = ("albumartist", "artist", "album", "year", "disc", "track", "title", "ignore")
FIELD = {"albumartist": "album_artist", "artist": "artist", "album": "album", "year": "year", "disc": "disc_no",
         "track": "track_no", "title": "title"}
NUMERIC = {"year": r"((?:1[89]|20)\d\d)", "disc": r"(\d{1,2})", "track": r"(\d{1,3})"}
PRESETS = ("{track} - {artist} - {title}", "{artist} - {title}", "{track} {title}", "{artist}/{album}/{track} {title}",
           "{artist} - {album}/{track} - {title}")


class PatternError(ValueError):
    """What's wrong with a pattern. `kind`: "unknown" (with `part`), "empty", "twice" (with `part`) or "dots"."""
    def __init__(self, message, kind, part=""):
        super().__init__(message)
        self.kind, self.part = kind, part


def compile_pattern(pattern):
    """(regex, [token per group], how many path parts it covers), or PatternError."""
    pattern = (pattern or "").strip().strip("/")
    names = re.findall(r"\{([^{}]*)\}", pattern)
    unknown = [n for n in names if n not in TOKENS]
    if unknown:
        raise PatternError("Unknown part: {%s}" % unknown[0], "unknown", unknown[0])
    kept = [n for n in names if n != "ignore"]
    if not kept:
        raise PatternError("The pattern has no parts to read", "empty")
    twice = [n for n in kept if kept.count(n) > 1]
    if twice:
        raise PatternError("{%s} is in the pattern twice" % twice[0], "twice", twice[0])
    if any(part.strip() in ("", ".", "..") for part in pattern.split("/")):
        raise PatternError("A folder part can't be empty", "dots")
    out, groups = [], []
    for piece in re.split(r"(\{[^{}]*\})", pattern):
        if piece.startswith("{") and piece.endswith("}"):
            name = piece[1:-1]
            out.append(NUMERIC.get(name, r"([^/]+?)"))
            groups.append(name)
        elif piece:
            # spaces around a separator may be missing or doubled in real names
            literal = re.escape(piece.strip(" ")) if piece.strip(" ") else ""
            lead = r"\s*" if piece[:1] == " " else ""
            trail = r"\s*" if piece[-1:] == " " else ""
            if not literal:
                out.append(r"\s+")
            else:
                out.append(lead + literal.replace(r"\ ", r"\s+").replace(" ", r"\s+") + trail)
    return re.compile("^" + "".join(out) + "$", re.IGNORECASE), groups, pattern.count("/") + 1


def _subject(path, parts, underscores):
    """The last `parts` parts of `path` (the file name without its extension), joined with "/", or None."""
    norm = os.path.normpath(path)
    pieces = norm.replace("\\", "/").split("/")
    pieces[-1] = os.path.splitext(pieces[-1])[0]
    pieces = [p for p in pieces if p]
    if len(pieces) < parts:
        return None
    text = "/".join(pieces[-parts:])
    return text if underscores else text.replace("_", " ")


def read_name(path, compiled, underscores=False):
    """{field: value} the pattern reads from `path`, or None when it doesn't fit."""
    regex, groups, parts = compiled
    text = _subject(path, parts, underscores)
    if text is None:
        return None
    m = regex.match(text)
    if not m:
        return None
    fields = {}
    for name, value in zip(groups, m.groups()):
        if name == "ignore":
            continue
        value = re.sub(r"\s+", " ", value).strip()
        if not value:
            return None
        fields[FIELD[name]] = int(value) if name in NUMERIC else value
    if fields.get("track_no") == 0:
        fields.pop("track_no")
    return fields or None


def _current(track, field):
    if field == "album_artist":
        return track.get("album_artist") if track.get("aa_tag", 1) else ""
    return track.get(field) or (0 if field in ("track_no", "disc_no", "year") else "")


def plan(tracks, pattern):
    """What every song would get: {"songs": [{"path", "name", "changes": {field: [now, new]}}] (only those that
    change), "same" (fit, nothing new), "unmatched" (don't fit), "skipped" (music servers, CUE sheets)}.
    Raises PatternError."""
    compiled = compile_pattern(pattern)
    underscores = "_" in pattern
    songs, same, unmatched, skipped = [], 0, 0, 0
    for t in tracks:
        path = t.get("path") or ""
        if not path or remote.is_remote(path) or cue.is_virtual(path) or "://" in path:
            skipped += 1
            continue
        fields = read_name(path, compiled, underscores)
        if fields is None:
            unmatched += 1
            continue
        changes = {}
        for field, new in fields.items():
            now = _current(t, field)
            if str(now) != str(new):
                changes[field] = [now, new]
        if not changes:
            same += 1
            continue
        name = _subject(path, compiled[2], True) or os.path.basename(path)
        songs.append({"path": path, "name": name, "changes": changes})
    return {"songs": songs, "same": same, "unmatched": unmatched, "skipped": skipped}
