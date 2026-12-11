"""Genres to browse: every genre in the library with what it holds, and one genre's own page (its albums,
artists and songs, and the genres that go with it). Songs count for each of their genres ("IDM; Ambient" is
under both), so a genre page finds every song tagged with it, main genre or not.

Pure functions over a Database."""
from collections import Counter

from . import genres as genre_names
from .db import fold


def overview(db):
    """[{name, albums, artists, tracks, seconds, plays, art, albumKey}] for every genre, most songs first. `art` is a
    cover from the genre's biggest album."""
    names, tracks, seconds, albums, artists, plays = {}, Counter(), Counter(), {}, {}, Counter()
    album_size, cover = Counter(), {}
    parsed = {}  # a genre text's [(key, name)]: a library has a few hundred texts, not one per song
    for genre, album_key, s_aa, duration, art, played in db.conn.execute(
            """SELECT t.genre, t.album_key, t.s_aa, t.duration, t.art, COALESCE(p.count, 0)
               FROM tracks t LEFT JOIN plays p ON p.path = t.path WHERE t.genre != ''"""):
        each = parsed.get(genre)
        if each is None:
            each = parsed[genre] = [(fold(name), name) for name in genre_names.split(genre)]
        for key, name in each:
            names.setdefault(key, name)
            tracks[key] += 1
            seconds[key] += duration or 0
            plays[key] += played
            albums.setdefault(key, set()).add(album_key)
            artists.setdefault(key, set()).add(s_aa)
            album_size[(key, album_key)] += 1
            if art and (key, album_key) not in cover:
                cover[(key, album_key)] = art
    out = []
    for key, name in names.items():
        best = max(albums[key], key=lambda a: (album_size[(key, a)], (key, a) in cover, a))
        out.append({"name": name, "tracks": tracks[key], "seconds": float(seconds[key]), "plays": plays[key],
                    "albums": len(albums[key]), "artists": len(artists[key]),
                    "art": cover.get((key, best), ""), "albumKey": best})
    out.sort(key=lambda g: (-g["tracks"], fold(g["name"])))
    return out


def page(db, name, top=200):
    """One genre: {name, tracks, albums, artists, seconds, albumList, artistList, songs (the most played,
    up to `top`), related: [{name, tracks}]}. `name` is matched case- and accent-insensitively."""
    sql, args = genre_names.prefilter(name, "t.s_genre")  # most songs ruled out without calling into Python
    rows = db._rows(
        f"""SELECT t.*, COALESCE(p.count, 0) AS plays FROM tracks t LEFT JOIN plays p ON p.path = t.path
            WHERE {sql} AND genre_has(t.genre, ?)""",
        (*args, name),
    )
    wanted = fold(name)
    shown = name
    related, album_rows, artist_rows = Counter(), {}, {}
    seconds = 0.0
    for r in rows:
        seconds += r["duration"] or 0
        for g in genre_names.split(r["genre"]):
            if fold(g) == wanted:
                shown = g
            else:
                related[g] += 1
        a = album_rows.setdefault(r["album_key"], {
            "album_key": r["album_key"], "album": r["album"], "album_artist": r["album_artist"],
            "year": r["year"] or 0, "n": 0, "duration": 0.0, "art": "", "plays": 0})
        a["n"] += 1
        a["duration"] += r["duration"] or 0
        a["plays"] += r["plays"]
        a["art"] = a["art"] or r["art"] or ""
        artist = r["album_artist"] or r["artist"] or ""
        ar = artist_rows.setdefault(fold(artist), {"name": artist, "tracks": 0, "plays": 0, "art": ""})
        ar["tracks"] += 1
        ar["plays"] += r["plays"]
        ar["art"] = ar["art"] or r["art"] or ""
    album_list = sorted(album_rows.values(), key=lambda a: (-a["plays"], -a["n"], fold(a["album"])))
    artist_list = sorted(artist_rows.values(), key=lambda a: (-a["tracks"], -a["plays"], fold(a["name"])))
    songs = sorted(rows, key=lambda r: (-r["plays"], fold(r["title"])))[:top]
    return {"name": shown, "tracks": len(rows), "albums": len(album_rows), "artists": len(artist_rows),
            "seconds": seconds, "albumList": album_list, "artistList": artist_list, "songs": songs,
            "related": [{"name": g, "tracks": n} for g, n in related.most_common(12)]}


def tracks(db, name):
    """Every song of a genre, album by album, for playing it all."""
    sql, args = genre_names.prefilter(name)
    return db._rows(
        f"""SELECT * FROM tracks WHERE {sql} AND genre_has(genre, ?)
            ORDER BY s_aa, year, album_key, disc_no, track_no""",
        (*args, name),
    )


# How the Songs page can be ordered: a key for sorting song rows (dicts as the Songs page holds them)
SONG_SORTS = ("title", "artist", "album", "genre", "year", "plays", "added", "composer", "bpm")


def play_counts(db):
    """{path: times played} for the songs played at least once."""
    return dict(db.conn.execute("SELECT path, count FROM plays WHERE count > 0"))


def song_sort_key(sort, db=None):
    """A sort key for `sort`, or None for title order (the list as it comes). "plays" asks `db` for play
    counts; "added" puts the newest songs first (ids grow as songs are added)."""
    def text(v):
        return fold(v or "")

    if sort == "plays":
        plays = play_counts(db) if db is not None else {}
        return lambda t: (-plays.get(t.get("path"), 0), text(t.get("title")))
    if sort == "added":
        return lambda t: -(t.get("id") or 0)
    if sort == "composer":  # songs without one last
        return lambda t: (not t.get("composer"), text(t.get("composer")), text(t.get("album")),
                          t.get("disc_no") or 0, t.get("track_no") or 0)
    if sort == "bpm":  # slowest first; songs whose tempo isn't known last
        return lambda t: (not t.get("bpm"), t.get("bpm") or 0, text(t.get("title")))

    if sort == "artist":
        return lambda t: (text(t.get("artist")), text(t.get("album")), t.get("disc_no") or 0, t.get("track_no") or 0)
    if sort == "album":
        return lambda t: (text(t.get("album")), t.get("disc_no") or 0, t.get("track_no") or 0)
    if sort == "genre":  # by main genre; songs without one last
        return lambda t: (not t.get("genre"), text(genre_names.main(t.get("genre"))), text(t.get("artist")),
                          text(t.get("album")), t.get("disc_no") or 0, t.get("track_no") or 0)
    if sort == "year":
        return lambda t: (-(t.get("year") or 0), text(t.get("album")), t.get("disc_no") or 0, t.get("track_no") or 0)
    return None
