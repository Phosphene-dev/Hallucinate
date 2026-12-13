"""Tags from file names: the pattern matching (core/namepattern.py) and the editor's preview, save and undo."""
import os

import pytest
from conftest import make_mp3, make_wav, wait_for

from hallucinate.core import namepattern
from hallucinate.core.db import Database
from hallucinate.core.scanner import Scanner


def read(path, pattern):
    return namepattern.read_name(path, namepattern.compile_pattern(pattern), "_" in pattern)


def test_patterns_read_names():
    assert read("/m/01 - Aurora Vale - Echoes of Dawn.mp3", "{track} - {artist} - {title}") == {
        "track_no": 1, "artist": "Aurora Vale", "title": "Echoes of Dawn"}
    # a title with a dash in it: the artist is the shortest that fits
    assert read("/m/03 - Band - Song - Live.flac", "{track} - {artist} - {title}") == {
        "track_no": 3, "artist": "Band", "title": "Song - Live"}
    # underscores are spaces, and spacing around a separator can be off
    assert read("/m/Blue_Harbor_-_Tidal_Wave.ogg", "{artist} - {title}") == {"artist": "Blue Harbor", "title": "Tidal Wave"}
    assert read("/m/Band-Song.mp3", "{artist} - {title}") == {"artist": "Band", "title": "Song"}
    # folders: each "/" steps up one
    assert read("/m/Aurora Vale/Northern Lights/02 Midnight Rain.mp3", "{artist}/{album}/{track} {title}") == {
        "artist": "Aurora Vale", "album": "Northern Lights", "track_no": 2, "title": "Midnight Rain"}
    assert read("/m/Band (1997) [FLAC]/05. Song.flac", "{album} ({year}) {ignore}/{track}. {title}") == {
        "album": "Band", "year": 1997, "track_no": 5, "title": "Song"}
    # what doesn't fit is left alone
    assert read("/m/Echoes of Dawn.mp3", "{track} - {artist} - {title}") is None
    assert read("/m/song.mp3", "{artist}/{album}/{a_very_deep}/{title}".replace("{a_very_deep}", "x")) is None
    assert read("/m/ab - .mp3", "{artist} - {title}") is None  # (an empty title)
    assert read("/m/Song.mp3", "{title}") == {"title": "Song"}


@pytest.mark.parametrize("pattern, kind", [("{name} - {title}", "unknown"), ("just text", "empty"),
                                           ("{ignore} - {ignore}", "empty"), ("{title} - {title}", "twice"),
                                           ("{artist}//{title}", "dots"), ("{ignore} " * 17 + "{title}", "long")])
def test_bad_patterns_say_why(pattern, kind):
    with pytest.raises(namepattern.PatternError) as err:
        namepattern.compile_pattern(pattern)
    assert err.value.kind == kind


def test_no_name_takes_long_to_turn_down():
    """Patterns whose parts can split a name many ways (as a regular expression would try) answer at once."""
    import time

    name = "/m/" + " ".join(["ab"] * 120) + ".mp3"
    for pattern in ("{artist} {album} {title}Q", "{ignore} {ignore} {ignore} {ignore} {artist} {album} {albumartist} {title}Q",
                    "{artist}{album}{albumartist}{title}{ignore}{ignore}Q"):
        started = time.perf_counter()
        assert read(name, pattern) is None
        assert time.perf_counter() - started < 1.0, pattern
    assert read("/m/" + "a" * 500 + ".mp3", "{title}") is None  # (a name too long to read is left alone)


def test_the_plan_shows_only_what_changes():
    tracks = [
        {"path": "/m/01 - A - One.mp3", "title": "01 - A - One", "artist": "Unknown Artist", "track_no": 0, "aa_tag": 0},
        {"path": "/m/02 - A - Two.mp3", "title": "Two", "artist": "A", "track_no": 2},  # already so
        {"path": "/m/Three.mp3", "title": "Three"},  # doesn't fit
        {"path": "/m/album.flac#2", "title": "x"},  # a CUE sheet song
        {"path": "subsonic://s1/abc", "title": "y"},  # a music server's
    ]
    plan = namepattern.plan(tracks, "{track} - {artist} - {title}")
    assert plan["same"] == 1 and plan["unmatched"] == 1 and plan["skipped"] == 2
    (song,) = plan["songs"]
    assert song["name"] == "01 - A - One"
    assert song["changes"] == {"track_no": [0, 1], "artist": ["Unknown Artist", "A"], "title": ["01 - A - One", "One"]}


@pytest.fixture
def lib(tmp_path):
    root = tmp_path / "Music"
    (root / "Band" / "Disc").mkdir(parents=True)
    make_mp3(root / "Band" / "Disc" / "01 - Band - First Light.mp3", "Old Title", "Someone", "Disc")
    make_mp3(root / "Band" / "Disc" / "02 - Band - Second Wind.mp3")  # no tags at all
    make_wav(root / "Band" / "Disc" / "03 - Band - Third.wav", "Third", "Band", "Disc")
    d = Database(tmp_path / "lib.db")
    Scanner(d, tmp_path / "art").scan([str(root)])
    d.close()
    return tmp_path, root / "Band" / "Disc"


def test_preview_save_and_undo(qapp, lib):
    from hallucinate.core.tags import read_track
    from hallucinate.metaedit import MetadataEditor

    tmp, folder = lib
    ed = MetadataEditor(tmp / "lib.db", tmp / "art")
    try:
        paths = sorted(str(folder / n) for n in os.listdir(folder))
        ed.previewNameTags("{track} - {artist} - {title}", paths)
        assert wait_for(lambda: not ed.nameTagsPreviewing and ed.nameTagsPlan.get("songs") is not None)
        plan = ed.nameTagsPlan
        assert plan["count"] == 3 and not plan["error"]
        saved = []
        ed.saved.connect(saved.append)
        ed.saveNameTags()
        assert wait_for(lambda: saved) and saved == [3]
        assert wait_for(lambda: ed.nameTagsCanUndo)
        first = read_track(paths[0])
        assert (first["title"], first["artist"], first["track_no"], first["album"]) == ("First Light", "Band", 1, "Disc")
        second = read_track(paths[1])
        assert (second["title"], second["artist"], second["track_no"]) == ("Second Wind", "Band", 2)
        assert ed.trackInfo(paths[1])["title"] == "Second Wind"  # the library follows
        third = read_track(paths[2])
        assert (third["title"], third["album"], third["track_no"]) == ("Third", "Disc", 3)  # (its album is kept)
        saved.clear()
        ed.undoNameTags()
        assert wait_for(lambda: saved) and wait_for(lambda: not ed.nameTagsCanUndo)
        first = read_track(paths[0])
        assert (first["title"], first["artist"], first["track_no"]) == ("Old Title", "Someone", 0)
        second = read_track(paths[1])
        assert second["title"] == "02 - Band - Second Wind" and second["artist"] == "Unknown Artist"
        ed.previewNameTags("{nope}", paths)
        assert wait_for(lambda: ed.nameTagsPlan.get("error"))
        assert "{nope}" in ed.nameTagsPlan["error"]
    finally:
        ed.shutdown()
