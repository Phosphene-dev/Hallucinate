"""Copying songs to a drive or folder: names any drive takes, songs already there left, a playlist beside them."""
import os

import pytest

from hallucinate.core import devicecopy


def song(tmp_path, name, data=b"x" * 100, **tags):
    p = tmp_path / "lib" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return {"path": str(p), "artist": "Artist", "album": "Album", "title": "Title", "track_no": 1, "duration": 10,
            **tags}


def test_names_any_drive_takes():
    assert devicecopy.safe_name('AC/DC: "Live" <1977>?') == "AC_DC_ _Live_ _1977__"
    assert devicecopy.safe_name("CON") == "_CON" and devicecopy.safe_name("nul.txt") == "_nul.txt"
    assert devicecopy.safe_name("...") == "_" and devicecopy.safe_name("  end. ") == "end"
    assert len(devicecopy.safe_name("x" * 300)) == devicecopy.MAX_PART


def test_copying_a_playlist_to_a_drive(tmp_path):
    a = song(tmp_path, "a.flac", title="One", album_artist="Band")
    b = song(tmp_path, "b.mp3", title="Two/Three", track_no=2)
    same_name = song(tmp_path, "c.mp3", title="Two/Three", track_no=2)  # would get b's name
    stream = {"path": "https://radio.example/s", "title": "Radio"}
    missing = {"path": str(tmp_path / "gone.mp3"), "title": "Gone"}
    drive = tmp_path / "drive"
    drive.mkdir()
    progress = []
    r = devicecopy.copy([a, b, same_name, stream, missing, a], str(drive), "Road: trip", progress=lambda d, t: progress.append((d, t)))
    assert r == {"copied": 3, "skipped": 0, "failed": 0, "left_out": 3, "playlist": "Road_ trip.m3u8"}
    assert (drive / "Band" / "Album" / "01 One.flac").read_bytes() == b"x" * 100
    assert (drive / "Artist" / "Album" / "02 Two_Three.mp3").exists()
    assert (drive / "Artist" / "Album" / "02 Two_Three (2).mp3").exists()
    assert progress[-1] == (3, 3)
    listed = (drive / "Road_ trip.m3u8").read_text(encoding="utf-8").splitlines()
    assert "Band/Album/01 One.flac" in listed and not any(line.startswith("/") for line in listed)
    assert not [n for n in os.listdir(drive / "Band" / "Album") if n.endswith(".part")]

    again = devicecopy.copy([a, b, same_name], str(drive), "Road: trip")  # only what's new is copied
    assert (again["copied"], again["skipped"]) == (0, 3)


def test_no_room_or_a_folder_that_cant_be_written(tmp_path, monkeypatch):
    a = song(tmp_path, "a.flac")
    drive = tmp_path / "drive"
    drive.mkdir()
    monkeypatch.setattr(devicecopy.shutil, "disk_usage", lambda p: type("U", (), {"free": 10})())
    with pytest.raises(OSError, match="room"):
        devicecopy.copy([a], str(drive))
    assert not os.listdir(drive)  # nothing started
    with pytest.raises(OSError):
        devicecopy.copy([a], str(tmp_path / "not-there"))


def test_stopping_part_way_leaves_only_whole_songs(tmp_path):
    songs = [song(tmp_path, f"{i}.flac", title=f"S{i}", track_no=i + 1) for i in range(5)]
    drive = tmp_path / "drive"
    drive.mkdir()
    done = []
    r = devicecopy.copy(songs, str(drive), "", progress=lambda d, t: done.append(d), stop=lambda: len(done) >= 2)
    assert r["copied"] == 2 and r["playlist"] == ""
    files = [n for _, _, names in os.walk(drive) for n in names]
    assert len(files) == 2 and not [n for n in files if n.endswith(".part")]


def test_the_library_copies_in_the_background_but_not_into_its_own_folders(qapp, tmp_path, monkeypatch):
    from conftest import wait_for

    from hallucinate.core.db import Database
    from hallucinate.userlib import UserLibrary

    db = Database(tmp_path / "lib.db")
    db.add_folder(str(tmp_path / "lib"))
    db.close()
    lib = UserLibrary(tmp_path / "lib.db", None)
    songs = [song(tmp_path, "a.flac")]
    monkeypatch.setattr(lib, "export_tracks", lambda kind: songs if kind == "playlist" else [])
    said = []
    lib.copied.connect(lambda r: said.append(dict(r)))
    try:
        lib.copyToFolder("playlist", "file://" + str(tmp_path / "lib" / "copies"), "Mine")
        assert said[-1]["error"] and not lib.copying  # inside the music folder: would be scanned back in
        lib.copyToFolder("liked", str(tmp_path), "Liked")
        assert said[-1]["error"]  # nothing to copy
        drive = tmp_path / "drive"
        drive.mkdir()
        lib.copyToFolder("playlist", "file://" + str(drive), "Mine")
        assert lib.copying
        assert wait_for(lambda: len(said) == 3 and not lib.copying)
        assert said[-1]["copied"] == 1 and said[-1]["error"] == "" and (drive / "Mine.m3u8").exists()
    finally:
        lib.shutdown()
