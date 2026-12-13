import json
import time

import pytest
from audio import FFMPEG, FORMATS, encode
from conftest import wait_for

pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg not installed")


def track(path, i=0, dur=1.5):
    return {"id": i, "path": str(path), "title": f"T{i}", "artist": "A", "album": "B", "duration": dur,
            "artUrl": ""}


@pytest.fixture
def make_player(qapp, tmp_path):
    made = []

    def make(session=True):
        from hallucinate.player import Player
        p = Player(session_file=(tmp_path / "session.json") if session else None)
        made.append(p)
        return p

    yield make
    for p in made:
        p.shutdown()


@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    d = tmp_path_factory.mktemp("clips")
    return [track(encode(d / f"c{i}.flac", "flac", seconds=1.2, title=f"C{i}"), i, 1.2) for i in range(6)]


def is_playing(p):
    return p.state == "Playing"


@pytest.mark.parametrize("ext", sorted(FORMATS))
def test_plays_and_seeks_every_format(make_player, tmp_path, ext):
    path = encode(tmp_path / ("a." + ext.split(".")[-1]), ext, seconds=3, title="x")
    p = make_player(session=False)
    p.playList([track(path, 1, 3)], 0)
    assert wait_for(lambda: is_playing(p) and p.position > 100), p.error
    assert p.error == ""
    assert 2500 < p.duration < 3500
    p.seek(2000)
    assert wait_for(lambda: p.position >= 1900), (ext, p.position)
    p.pause()
    assert p.state == "Paused"
    p.seek(500)
    assert wait_for(lambda: 400 <= p.position <= 900), (ext, p.position)
    p.seek(10**9)  # clamps
    assert p.position <= p.duration
    p.seek(-5)
    assert wait_for(lambda: p.position < 200)


def test_end_of_queue_stops(make_player, clips):
    p = make_player(session=False)
    p.playList(clips[:2], 0)
    assert wait_for(lambda: p.currentIndex == 1, 6)
    assert wait_for(lambda: p.state == "Stopped", 6)
    assert p.currentIndex == 1


def test_repeat_all_wraps(make_player, clips):
    p = make_player(session=False)
    p.setRepeat(1)
    p.playList(clips[:2], 0)
    assert wait_for(lambda: p.currentIndex == 1, 5)
    assert wait_for(lambda: p.currentIndex == 0 and is_playing(p), 5)


def test_repeat_one_loops(make_player, clips):
    p = make_player(session=False)
    p.setRepeat(2)
    p.playList(clips[:2], 0)
    time.sleep(0)
    assert wait_for(lambda: p.position > 800, 5)
    assert wait_for(lambda: p.position < 600 and is_playing(p), 5)
    assert p.currentIndex == 0


def test_manual_next_wraps_and_previous(make_player, clips):
    p = make_player(session=False)
    p.playList(clips[:3], 2)
    p.next()
    assert p.currentIndex == 0
    p.next()
    assert p.currentIndex == 1
    assert wait_for(lambda: is_playing(p))
    p.previous()  # position < 3s -> goes back
    assert p.currentIndex == 0
    p.previous()  # history remembers the previous manual wrap
    assert p.currentIndex == 2


def test_gapless_swaps_preloaded_voice(make_player, clips):
    p = make_player(session=False)
    t0 = time.monotonic()
    p.playList(clips[:3], 0)
    assert wait_for(lambda: p.currentIndex == 2 and p.state == "Playing", 8)
    assert wait_for(lambda: p.state == "Stopped", 6)
    elapsed = time.monotonic() - t0
    assert p.gapless_swaps == 2, p.gapless_swaps
    # 3 x 1.2s of audio; all transitions together may add at most a short pause.
    assert elapsed < 3.6 + 1.2, elapsed
    assert p.error == ""


def test_shuffle_visits_everything_once(make_player, clips):
    p = make_player(session=False)
    p.setShuffle(True)
    p.playList(clips, 0)
    seen = [p.currentIndex]
    for _ in range(5):
        peek = p._compute_next(auto=False)
        p.next()
        assert p.currentIndex == peek
        seen.append(p.currentIndex)
    assert sorted(seen) == list(range(6))
    assert p._compute_next(auto=True) is None  # shuffle exhausted, repeat off
    p.setRepeat(1)
    assert p._compute_next(auto=True) not in (None, p.currentIndex)


def test_shuffle_toggle_midway_keeps_current(make_player, clips):
    p = make_player(session=False)
    p.playList(clips, 3)
    p.toggleShuffle()
    assert p.shuffle and p.currentIndex == 3
    assert p._compute_next(auto=False) != 3
    p.toggleShuffle()
    assert p._compute_next(auto=False) == 4


def test_several_queue_entries_at_once(make_player, clips):
    """The selection bar's queue actions: several entries removed or moved up next, one Undo for each."""
    p = make_player(session=False)
    p.playList(clips[:6], 2)
    titles = lambda: [t["title"] for t in p.queue]  # noqa: E731
    p.moveIndexesNext([0, 5, 4])  # from before and after the current song, in queue order
    assert titles() == ["T1", "T2", "T0", "T4", "T5", "T3"]
    assert p.current["title"] == "T2" and p.currentIndex == 1
    p.undoQueue()
    assert titles() == ["T0", "T1", "T2", "T3", "T4", "T5"] and p.current["title"] == "T2"
    p.removeIndexes([0, 3, 5, 99])
    assert titles() == ["T1", "T2", "T4"] and p.current["title"] == "T2"
    assert p.undoQueue()
    assert titles() == ["T0", "T1", "T2", "T3", "T4", "T5"]


def test_queue_operations(make_player, clips):
    p = make_player(session=False)
    p.playList(clips[:3], 1)
    p.enqueue(clips[3])
    p.playNext(clips[4])
    assert [t["title"] for t in p.queue] == ["T0", "T1", "T4", "T2", "T3"]
    assert p.currentIndex == 1
    p.removeAt(0)
    assert p.currentIndex == 0 and p.current["title"] == "T1"
    p.moveItem(3, 0)
    assert p.currentIndex == 1 and p.current["title"] == "T1"
    assert [t["title"] for t in p.queue] == ["T3", "T1", "T4", "T2"]
    p.removeAt(1)  # remove current
    assert p.current["title"] == "T4"
    p.removeAt(99)
    p.clearQueue()
    assert not p.hasTrack and p.currentIndex == -1 and p.queueLength == 0
    p.next()
    p.previous()
    p.play()
    p.seek(100)  # no crash on an empty queue


def test_enqueue_on_empty_loads_without_playing(make_player, clips):
    p = make_player(session=False)
    p.enqueue(clips[0])
    assert p.hasTrack and p.state != "Playing"
    p.play()
    assert wait_for(lambda: is_playing(p))


def test_missing_track_skips_to_next(make_player, clips, tmp_path):
    p = make_player(session=False)
    p.playList([track(tmp_path / "missing.flac", 9), track(tmp_path / "also-missing.mp3", 8), clips[0]], 0)
    assert p.currentIndex == 2 and p.current["title"] == "T0"
    assert wait_for(lambda: is_playing(p))


def test_corrupt_track_skips_to_next(make_player, clips, tmp_path):
    corrupt = tmp_path / "broken.flac"
    corrupt.write_bytes(b"fLaC" + b"\xff" * 100)
    p = make_player(session=False)
    p.playList([track(corrupt, 9), clips[0]], 0)
    assert p.currentIndex == 1 and p.current["title"] == "T0"
    assert wait_for(lambda: is_playing(p))


def test_decoder_error_skips_to_next(make_player, clips, qapp):
    p = make_player(session=False)
    p.playList(clips[:2], 0)
    assert wait_for(lambda: is_playing(p))
    p._on_error(0, "decoder failure")
    assert wait_for(lambda: p.currentIndex == 1 and is_playing(p), timeout=4)


def test_all_missing_tracks_fail_cleanly(make_player, tmp_path):
    p = make_player(session=False)
    tracks = [track(tmp_path / f"missing{i}.mp3", i) for i in range(3)]
    p.playList(tracks, 0)
    assert not p.hasTrack and p.state == "Stopped" and "File not found" in p.error


def test_volume_clamped_and_persisted(make_player):
    p = make_player(session=False)
    p.setVolume(5)
    assert p.volume == 1.0
    p.setVolume(-1)
    assert p.volume == 0.0
    p.setVolume(0.37)
    assert make_player(session=False).volume == pytest.approx(0.37)


# ---- session restore ------------------------------------------------------
def test_session_roundtrip(make_player, clips, tmp_path):
    p = make_player()
    p.setRepeat(1)
    p.setShuffle(True)
    p.playList(clips[:4], 2)
    assert wait_for(lambda: p.position > 100)
    p.seek(700)
    assert wait_for(lambda: p.position >= 650)
    p.pause()
    saved_pos = p.position
    p.saveSession()
    p.shutdown()

    q = make_player()
    assert q.restoreSession()
    assert q.currentIndex == 2 and q.queueLength == 4
    assert q.shuffle and q.repeat == 1
    assert q.state != "Playing"
    assert wait_for(lambda: abs(q.position - saved_pos) < 250), (q.position, saved_pos)
    q.play()
    assert wait_for(lambda: is_playing(q))


def test_session_keeps_missing_files_without_checking_each_one(make_player, clips, tmp_path, monkeypatch):
    # Restoring doesn't look at every file (that would hold the window up on a slow disk): one that's gone is
    # passed over when it comes up, as when playing.
    import shutil

    from hallucinate import player as player_module
    d = tmp_path / "gone"
    d.mkdir()
    gone = [track(shutil.copy(c["path"], d / f"{i}.flac"), i) for i, c in enumerate(clips[:3])]
    p = make_player()
    p.playList(gone + clips[3:5], 3)
    p.pause()
    p.saveSession()
    (d / "0.flac").unlink()
    (d / "2.flac").unlink()
    q = make_player()
    checked = []
    real_isfile = player_module.os.path.isfile
    monkeypatch.setattr(player_module.os.path, "isfile", lambda f: checked.append(f) or real_isfile(f))
    assert q.restoreSession()
    assert str(d / "0.flac") not in checked  # only the song being loaded is looked at
    assert q.queueLength == 5
    assert q.current["title"] == "T3" and q.currentIndex == 3
    q.playIndex(2)  # gone: the next one that can play takes its place
    assert wait_for(lambda: q.currentIndex == 3)


def test_session_current_track_deleted(make_player, clips, tmp_path):
    import shutil
    f = shutil.copy(clips[0]["path"], tmp_path / "x.flac")
    p = make_player()
    p.playList([track(f, 0), clips[1]], 0)
    p.pause()
    p.saveSession()
    (tmp_path / "x.flac").unlink()
    q = make_player()
    assert q.restoreSession() and q.current["title"] == "T1"


@pytest.mark.parametrize("content", ["", "{", "[]", '{"queue": 5}', '{"queue": [1, "a", null]}',
                                     '{"queue": [], "index": 0}', "\x00\x01"])
def test_corrupt_session_file_is_ignored(make_player, tmp_path, content):
    (tmp_path / "session.json").write_text(content)
    p = make_player()
    assert p.restoreSession() is False
    assert not p.hasTrack


def test_no_session_file(make_player):
    assert make_player().restoreSession() is False


def test_session_file_is_valid_json(make_player, clips, tmp_path):
    p = make_player()
    p.playList(clips[:2], 0)
    p.saveSession()
    data = json.loads((tmp_path / "session.json").read_text())
    assert data["index"] == 0 and len(data["queue"]) == 2


def test_played_signal_after_half(make_player, tmp_path):
    p = make_player()
    f = encode(tmp_path / "x.wav", "wav", seconds=2.0)
    got = []
    p.played.connect(got.append)
    p.playList([track(f, 1, 2.0)], 0)
    assert wait_for(lambda: got, timeout=8)
    assert got[0]["path"] == str(f)
    time.sleep(0.5)
    assert len(got) == 1


def test_replaygain_factor():
    from hallucinate.player import replaygain_factor
    t = {"rg_track": -6.0, "rg_album": -3.0, "rg_peak": 0.5}
    assert replaygain_factor(t, "off") == 1.0
    assert replaygain_factor(None, "track") == 1.0
    assert abs(replaygain_factor({"rg_track": -6.0}, "track") - 0.501) < 0.01
    assert abs(replaygain_factor({"rg_track": -6.0, "rg_album": -3.0}, "album") - 0.708) < 0.01
    assert abs(replaygain_factor({"rg_track": -6.0}, "album") - 0.501) < 0.01  # falls back
    assert replaygain_factor({"rg_track": 12.0, "rg_peak": 0.5}, "track") == 2.0  # peak clamp
    assert replaygain_factor({"rg_track": -6.0}, "track", preamp_db=6.0) == pytest.approx(1.0)
    assert replaygain_factor({"rg_track": None}, "track") == 1.0


def test_replaygain_sets_output_volume(make_player, tmp_path):
    p = make_player(session=False)
    p.setVolume(1.0)
    f = encode(tmp_path / "g.wav", "wav", seconds=2.0)
    t = track(f, 1, 2.0)
    t["rg_track"] = -6.0
    p.setReplayGainMode("track")
    p.playList([t], 0)
    assert abs(p._voice.audio.volume() - 0.501) < 0.01
    p.setReplayGainMode("off")
    assert p._voice.audio.volume() == pytest.approx(1.0)
    p.setReplayGainMode("off")


def test_crossfade_overlaps_tracks(make_player, tmp_path):
    p = make_player(session=False)
    p.setVolume(1.0)
    p.setCrossfade(1)
    tracks = [track(encode(tmp_path / f"x{i}.flac", "flac", seconds=4, title=f"x{i}"), i, 4) for i in range(2)]
    p.playList(tracks, 0)
    assert wait_for(lambda: is_playing(p) and p.position > 100)
    p.seek(2500)
    assert wait_for(lambda: p._fading, timeout=6)
    assert p.currentIndex == 1
    old = p._standby
    assert old.player.playbackState().name == "PlayingState"
    assert wait_for(lambda: not p._fading, timeout=4)
    assert old.player.playbackState().name != "PlayingState"
    assert p._voice.audio.volume() == pytest.approx(1.0)
    p.setCrossfade(0)


def test_where_a_songs_sound_ends():
    from hallucinate.player import sound_end

    loud = [1.0] * 500
    assert sound_end(loud + [0.0] * 100, 60_000) == 50_000  # ten seconds of silence at the end
    assert sound_end(loud + [0.004] * 100, 60_000) == 50_000  # (a hiss far below the music is silence too)
    assert sound_end(loud + [0.0] * 5, 60_000) == 60_000  # half a second: not worth it
    assert sound_end(loud + [0.0] * 50 + [0.5] * 50, 60_000) == 60_000  # a hidden track after the silence
    assert sound_end([0.0] * 600, 60_000) == 60_000 and sound_end([], 60_000) == 60_000 and sound_end(loud, 0) == 0


def test_crossfade_skips_the_silence_a_song_ends_with(make_player, tmp_path):
    p = make_player(session=False)
    p.setVolume(1.0)
    p.setCrossfade(1)
    assert p.crossfadeSkipSilence  # (on unless switched off)
    tracks = [track(encode(tmp_path / f"s{i}.flac", "flac", seconds=8, title=f"s{i}"), i, 8) for i in range(2)]
    p.playList(tracks, 0)
    assert wait_for(lambda: is_playing(p) and p.position > 100 and p._voice.duration() > 0)
    p._waveform = [1.0] * 300 + [0.0] * 300  # its sound ends halfway: the rest is silence
    p.seek(2500)
    assert wait_for(lambda: p._fading, timeout=6)
    assert p.currentIndex == 1 and p._standby.position() < 4500  # faded where its sound ended, not at 7 s
    assert wait_for(lambda: not p._fading, timeout=4)
    p.setCrossfadeSkipSilence(False)
    assert not p.crossfadeSkipSilence and p._crossfade_end(8000) == 8000
    p.setCrossfadeSkipSilence(True)
    p.setCrossfade(0)


def test_the_alarms_fade_in_is_on_top_of_the_volume(make_player, tmp_path):
    p = make_player(session=False)
    p.setVolume(1.0)
    p.playList([track(encode(tmp_path / "w.flac", "flac", seconds=2), 0, 2)], 0)
    p.set_wake_gain(0.25)
    assert p._voice.audio.volume() == pytest.approx(0.25) and p.volume == pytest.approx(1.0)
    p.set_wake_gain(1.0)
    assert p._voice.audio.volume() == pytest.approx(1.0)


def test_no_crossfade_between_songs_of_one_album_unless_asked(make_player, tmp_path):
    p = make_player(session=False)
    p.setCrossfade(1)
    assert not p.crossfadeAlbums
    tracks = [dict(track(encode(tmp_path / f"a{i}.flac", "flac", seconds=4, title=f"a{i}"), i, 4), album_key="b|a")
              for i in range(2)]
    p.playList(tracks, 0)
    assert wait_for(lambda: is_playing(p) and p.position > 100)
    p.seek(2500)
    assert wait_for(lambda: p.currentIndex == 1, timeout=6)
    assert not p._fading  # gapless, as the album runs
    p.setCrossfadeAlbums(True)
    assert p.crossfadeAlbums
    p.setCrossfade(0)


def test_pause_and_play_fade(make_player, tmp_path):
    p = make_player(session=False)
    p.setVolume(1.0)
    p.setPauseFade(200)
    assert p.pauseFade == 200
    p.playList([track(encode(tmp_path / "f.flac", "flac", seconds=4), 0, 4)], 0)
    assert wait_for(lambda: is_playing(p) and p.position > 100)
    p.pause()
    assert p._pausing and is_playing(p)  # still playing, getting quieter
    p.toggle()  # changed their mind: back up from where it was
    assert not p._pausing and p._pause_goal == 1.0
    assert wait_for(lambda: p._pause_gain == 1.0)
    p.pause()
    assert wait_for(lambda: p.state == "Paused")
    assert p._pause_gain == 1.0
    p.play()
    assert p._pause_gain < 1.0  # comes in from silence
    assert wait_for(lambda: p._pause_gain == 1.0 and is_playing(p))
    p.setPauseFade(0)
    p.pause()
    assert p.state == "Paused"  # at once, as before


def test_eq_enabled_plays_and_seeks(make_player, tmp_path):
    from PySide6.QtMultimedia import QMediaDevices
    if QMediaDevices.defaultAudioOutput().isNull():
        pytest.skip("no audio output device")
    p = make_player(session=False)
    f = encode(tmp_path / "eq.flac", "flac", seconds=3)
    p.setEqPreset("Rock")
    p.setEqEnabled(True)
    assert p.eqEnabled and p.eqPreset == "Rock"
    p.playList([track(f, 1, 3)], 0)
    assert wait_for(lambda: is_playing(p) and p.position > 300), p.error
    assert p._voice.tap is not None and not p._voice.tap.failed
    p.pause()
    assert p.state == "Paused"
    p.seek(1500)
    p.play()
    assert wait_for(lambda: p.position > 1700)
    p.setEqEnabled(False)
    assert p._voice.tap is None and p._voice.audio.volume() > 0
    assert wait_for(lambda: p.position > 1900)
    assert p.error == ""


def test_speed_persists_and_applies(make_player):
    p = make_player()
    p.setSpeed(1.5)
    assert p.speed == 1.5 and all(v.player.playbackRate() == 1.5 for v in p._voices)
    p.setSpeed(9)
    assert p.speed == 2.0
    p.setSpeed(1.0)
    assert p.speed == 1.0


def test_sleep_timer_pauses_and_fades(make_player):
    p = make_player(session=False)
    p.setSleepMinutes(1)
    assert p.sleepRemaining == 60
    p._sleep_left = 8
    p._sleep_tick()
    assert p.sleepRemaining == 7 and 0 < p._sleep_gain < 1
    p._sleep_left = 1
    p._sleep_tick()
    assert p.sleepRemaining == -1 and p._sleep_gain == 1.0 and not p._sleep_timer.isActive()
    p.setSleepMinutes(5)
    p.setSleepMinutes(0)
    assert p.sleepRemaining == -1
    p.setSleepAfterTrack(True)
    assert p.sleepAfterTrack


def test_sleep_after_track_pauses_on_next_track(make_player, clips):
    p = make_player(session=False)
    p.setSleepAfterTrack(True)
    p.playList(clips[:3], 0)
    assert wait_for(lambda: is_playing(p) and p.currentIndex == 0)
    assert wait_for(lambda: not p.sleepAfterTrack, timeout=8)
    assert p.currentIndex == 1 and wait_for(lambda: not is_playing(p))


def test_move_item_tracks_current(make_player, clips):
    p = make_player(session=False)
    p.setQueue(clips[:4], 1) if hasattr(p, "setQueue") else p.playList(clips[:4], 1)
    cur = p.currentIndex
    p.moveItem(cur, 3)
    assert p.currentIndex == 3
    p.moveItem(0, 3)
    assert p.currentIndex == 2


def test_audio_outputs_are_created_in_cpp(make_player):
    # Qt's FFmpeg renderer thread calls disconnectNotify() on the output while holding Qt's signal-slot lock;
    # a Python-created output needs the GIL there and can deadlock against the GUI thread (seek, then next).
    from shiboken6 import Shiboken

    p = make_player(session=False)
    for voice in p._voices:
        assert not Shiboken.createdByPython(voice.audio)
        assert voice.player.audioOutput() is voice.audio
        assert voice.audio.parent() is p


def test_transition_plays_whole_track_and_joins_without_gap(make_player, clips):
    # Decoded buffers arrive at playback time, so they show how much of each track was played and when.
    from PySide6.QtMultimedia import QAudioBufferOutput

    p = make_player(session=False)
    buffers = {0: [], 1: []}
    for n, voice in enumerate(p._voices):
        output = QAudioBufferOutput(voice.player)
        voice.player.setAudioBufferOutput(output)
        output.audioBufferReceived.connect(
            lambda buf, n=n: buf.frameCount() and buffers[n].append((time.monotonic() * 1000, buf.duration() / 1000))
        )
    p.playList(clips[:2], 0)
    # Spin the event loop tightly: wait_for's default 20 ms naps would delay the handoff timer and the timestamps.
    assert wait_for(lambda: p.currentIndex == 1 and buffers[1], 6, step=1)
    first, second = buffers[0], buffers[1]
    played = sum(duration for _, duration in first)
    assert played >= 1190, f"first track cut short: {played:.0f} of 1200 ms played"
    last_at, last_duration = first[-1]
    gap = second[0][0] - (last_at + last_duration)
    assert -50 <= gap <= 50, f"{gap:+.0f} ms between tracks"
    assert p.gapless_swaps == 1


def test_queue_changes_can_be_undone(make_player, clips):
    p = make_player(session=False)
    p.playList(clips[:4], 1)
    assert wait_for(lambda: is_playing(p))
    assert not p.canUndoQueue  # nothing was there before
    titles = lambda: [t["title"] for t in p.queue]  # noqa: E731

    p.moveItem(3, 0)
    assert titles() == ["T3", "T0", "T1", "T2"] and p.undoLabel == "Song moved"
    p.removeAt(3)
    assert titles() == ["T3", "T0", "T1"]
    assert p.undoQueue() == "Song removed"
    assert titles() == ["T3", "T0", "T1", "T2"]
    assert p.undoQueue() == "Song moved"
    assert titles() == ["T0", "T1", "T2", "T3"]
    assert p.currentIndex == 1 and p.current["title"] == "T1" and is_playing(p)  # the song carried on
    assert not p.canUndoQueue and p.undoQueue() == ""

    p.clearQueue()
    assert p.queue == [] and not p.hasTrack
    assert p.undoQueue() == "Queue cleared"
    assert titles() == ["T0", "T1", "T2", "T3"] and p.currentIndex == 1
    assert wait_for(lambda: is_playing(p))  # it was playing when cleared, so it plays again

    p.playList(clips[4:6], 0)  # playing something else replaces the queue: also undoable
    assert p.undoLabel == "Queue replaced"
    p.undoQueue()
    assert titles() == ["T0", "T1", "T2", "T3"] and p.current["title"] == "T1"
    assert wait_for(lambda: is_playing(p))  # undoing while music plays keeps the music playing


def test_sound_devices_changing_while_idle_wait_until_play(make_player):
    """A monitor going to sleep takes its HDMI sound away: nothing is reconfigured while nothing plays."""
    player = make_player()
    calls = []
    player._reapply_outputs = lambda: calls.append(1)
    player._on_audio_outputs_changed()
    assert calls == [] and player._outputs_changed
    player.play()
    assert calls == [1] and not player._outputs_changed


def test_a_song_on_a_slow_disk_opens_without_holding_the_window(make_player, clips, monkeypatch):
    """A disk waking up (or a network share) answers late: the window carries on and the song plays after."""
    import threading

    import hallucinate.player as player_mod

    real, gate = player_mod._playable, threading.Event()

    def slow(path):
        gate.wait(5)
        return real(path)

    monkeypatch.setattr(player_mod, "_playable", slow)
    player = make_player(session=False)
    started = time.monotonic()
    player.playList([clips[0]], 0)
    assert time.monotonic() - started < 1.0  # didn't wait for the disk
    assert player.error == "Opening…" and not is_playing(player)
    monkeypatch.setattr(player_mod, "_playable", real)
    gate.set()
    assert wait_for(lambda: is_playing(player)), player.error
    assert player.error == ""


def test_a_song_whose_disk_never_answers_says_so(make_player, clips, monkeypatch):
    import threading

    import hallucinate.player as player_mod

    gate = threading.Event()
    monkeypatch.setattr(player_mod, "FILE_TIMEOUT_MS", 300)
    monkeypatch.setattr(player_mod, "_playable", lambda _p: gate.wait(10))
    player = make_player(session=False)
    player.playList([clips[0], clips[1]], 0)
    assert wait_for(lambda: "didn't open" in player.error), player.error
    assert not is_playing(player) and player.currentIndex == 0
    gate.set()  # its late answer changes nothing now
    time.sleep(0.2)
    assert "didn't open" in player.error


def test_switching_away_from_a_file_still_opening_sets_it_aside(make_player, clips):
    from PySide6.QtMultimedia import QMediaPlayer

    import hallucinate.player as player_mod

    player = make_player(session=False)
    player.playList([clips[0], clips[1]], 0)
    voice = player._voice
    old = voice.player
    status = QMediaPlayer.MediaStatus.LoadingMedia
    old.mediaStatus = lambda: status  # still opening (a disk waking up)
    player.next()
    assert voice.player is not old and any(item[0] is old for item in player_mod._set_aside)
    assert player_mod.still_opening()
    status = QMediaPlayer.MediaStatus.LoadedMedia
    assert not player_mod.still_opening()
    assert wait_for(lambda: is_playing(player)), player.error


# ---- queue and transport fixes ---------------------------------------------------------------------------
def test_play_next_wins_over_shuffle(make_player, clips):
    p = make_player(session=False)
    p.setShuffle(True)
    p.playList(clips[:4], 0)
    p.pause()
    for _ in range(3):  # a pick made before still gives way to "play next"
        p._compute_next(auto=False)
    p.playNext(clips[5])
    assert p.queue[p.currentIndex + 1]["title"] == "T5"
    p.next()
    assert p.current["title"] == "T5"


def test_removing_the_last_song_while_it_plays_stops_instead_of_replaying(make_player, clips):
    p = make_player(session=False)
    p.playList(clips[:3], 2)
    assert wait_for(lambda: is_playing(p))
    p.removeAt(2)
    assert p.currentIndex == 1 and p.current["title"] == "T1"
    assert not is_playing(p)
    p.setRepeat(1)  # with repeat all it goes round to the first instead
    p.playIndex(1)
    assert wait_for(lambda: is_playing(p))
    p.removeAt(1)
    assert p.currentIndex == 0
    assert wait_for(lambda: is_playing(p))


def test_play_after_the_queue_ended_carries_on_with_songs_added_since(make_player, clips):
    p = make_player(session=False)
    p.playList(clips[:1], 0)
    assert wait_for(lambda: p.state == "Stopped" and p._ended, 6)
    p.enqueue(clips[1])
    p.play()
    assert p.current["title"] == "T1"
    assert wait_for(lambda: is_playing(p))


def test_sound_devices_changed_while_paused_apply_when_a_song_starts(make_player, clips):
    p = make_player(session=False)
    p.enqueueAll(clips[:2])  # loaded, not playing
    calls = []
    p._reapply_outputs = lambda: calls.append(1)
    p._on_audio_outputs_changed()
    assert calls == []
    p.playIndex(1)  # starting a song (not only the play button) sets the output up first
    assert calls == [1] and not p._outputs_changed


def test_live_radio_cannot_be_seeked(make_player):
    p = make_player(session=False)
    seeks = []
    p.seeked.connect(seeks.append)
    p._queue = [{"path": "http://127.0.0.1:9/live", "kind": "station", "station": "S", "title": "S"}]
    p._index = 0
    assert not p.canSeek
    p.seek(5000)
    p.seekBy(5000)
    assert seeks == []


def test_can_seek_follows_the_length(make_player):
    p = make_player(session=False)
    changes = []
    p.canSeekChanged.connect(lambda: changes.append(1))
    p.durationChanged.emit()  # a length only known once the song has loaded
    assert changes


def test_mute_remembers_the_volume(make_player):
    p = make_player(session=False)
    p.setVolume(0.6)
    p.toggleMute()
    assert p.muted and p.volume == 0.0
    p.toggleMute()
    assert not p.muted and p.volume == pytest.approx(0.6)


def test_sleep_timer_can_be_given_longer(make_player):
    p = make_player(session=False)
    p.addSleepMinutes(15)
    assert p.sleepRemaining == -1  # no timer running: nothing to extend
    p.setSleepMinutes(5)
    p.addSleepMinutes(15)
    assert p.sleepRemaining == 20 * 60
    p.setSleepMinutes(0)


def test_clear_upcoming_and_time_left(make_player, clips):
    p = make_player(session=False)
    p.playList(clips[:4], 1)
    p.pause()
    assert p.upcomingCount == 2 and p.upcomingSeconds == 2  # two songs of 1.2 s
    p.clearUpcoming()
    assert [t["title"] for t in p.queue] == ["T0", "T1"] and p.current["title"] == "T1"
    assert p.upcomingCount == 0 and p.undoLabel == "Upcoming songs cleared"
    p.undoQueue()
    assert p.queueLength == 4 and p.current["title"] == "T1"


# ---- session -------------------------------------------------------------------------------------------
def test_session_saves_just_the_position_while_the_queue_is_unchanged(make_player, tmp_path):
    clip = track(encode(tmp_path / "long.flac", "flac", seconds=3, title="L"), 9, 3)
    p = make_player()
    p.playList([clip], 0)
    assert wait_for(lambda: is_playing(p) and p.position > 100), p.error
    p.pause()
    p.saveSession()
    before = (tmp_path / "session.json").read_bytes()
    p.seek(1500)
    assert wait_for(lambda: abs(p.position - 1500) < 200)
    p.saveSession()
    assert (tmp_path / "session.json").read_bytes() == before  # the queue isn't written again
    assert abs(json.loads((tmp_path / "session.pos").read_text())["position"] - 1500) < 200
    p.shutdown()
    q = make_player()
    assert q.restoreSession()
    assert wait_for(lambda: abs(q.position - 1500) < 250), q.position
    q.enqueue(clips_like(clip))  # a changed queue is written in full again
    q.saveSession()
    assert len(json.loads((tmp_path / "session.json").read_text())["queue"]) == 2


def clips_like(t):
    return dict(t, id=t["id"] + 1, title="L2")


def test_session_keeps_what_shuffle_has_played(make_player, clips):
    p = make_player()
    p.setShuffle(True)
    p.playList(clips[:5], 0)
    p.pause()
    p.next()
    p.next()
    p.pause()
    played = set(p._played)
    assert len(played) == 3
    p.saveSession()
    p.shutdown()
    q = make_player()
    assert q.restoreSession()
    assert q._played == played


def test_restored_place_survives_a_slow_disk(make_player, tmp_path, monkeypatch):
    import threading

    import hallucinate.player as player_mod

    clip = track(encode(tmp_path / "slow.flac", "flac", seconds=3, title="S"), 7, 3)
    p = make_player()
    p.playList([clip], 0)
    assert wait_for(lambda: is_playing(p) and p.position > 100), p.error
    p.seek(1800)
    assert wait_for(lambda: abs(p.position - 1800) < 200)
    p.pause()
    p.saveSession()
    p.shutdown()
    real, gate = player_mod._playable, threading.Event()
    monkeypatch.setattr(player_mod, "_playable", lambda path: gate.wait(5) and real(path))
    q = make_player()
    assert q.restoreSession()
    assert q.error == "Opening…"
    gate.set()
    assert wait_for(lambda: abs(q.position - 1800) < 250), q.position


def test_sleep_after_album_pauses_when_the_next_song_is_from_another(make_player, clips):
    p = make_player(session=False)
    songs = [dict(c, album_key="a|one") for c in clips[:2]] + [dict(clips[2], album_key="b|two")]
    p.playList(songs, 0)
    assert wait_for(lambda: is_playing(p) and p.currentIndex == 0)
    p.setSleepAfterAlbum(True)
    assert p.sleepAfterAlbum and not p.sleepAfterTrack
    assert wait_for(lambda: not p.sleepAfterAlbum, timeout=10)
    assert p.currentIndex == 2 and wait_for(lambda: not is_playing(p))


def test_the_songs_to_come_are_shuffled_once_and_can_be_put_back(make_player, clips):
    import random

    random.seed(3)
    p = make_player(session=False)
    p.playList(clips[:6], 1)
    before = [t["path"] for t in p.queue]
    p.shuffleUpcoming()
    after = [t["path"] for t in p.queue]
    assert after[:2] == before[:2] and sorted(after[2:]) == sorted(before[2:]) and after != before
    assert p.currentIndex == 1 and not p.shuffle
    p.undoQueue()
    assert [t["path"] for t in p.queue] == before


def test_the_songs_to_come_are_put_in_a_given_order(make_player, clips):
    p = make_player(session=False)
    p.playList(clips[:5], 1)
    before = [t["path"] for t in p.queue]
    assert p.current_path() == before[1] and p.upcoming_paths() == before[2:]
    assert not p.order_upcoming([2, 0, 1], before[1:4])  # (the queue isn't what it was when the order was made)
    assert p.order_upcoming([2, 0, 1], before[2:])
    assert [t["path"] for t in p.queue] == before[:2] + [before[4], before[2], before[3]]
    assert p.currentIndex == 1 and p.canUndoQueue
    p.undoQueue()
    assert [t["path"] for t in p.queue] == before


def test_volume_step_and_maximum(make_player):
    p = make_player(session=False)
    p.setVolume(0.5)
    p.setVolumeStep(0.02)
    p.nudgeVolume(1)
    assert p.volume == pytest.approx(0.52)
    p.nudgeVolume(-2)
    assert p.volume == pytest.approx(0.48)
    p.setMaxVolume(0.4)
    assert p.volume == pytest.approx(0.4)  # brought down to the new cap
    p.setVolume(1.0)
    assert p.volume == pytest.approx(0.4)
    p.toggleMute()
    p.nudgeVolume(1)
    assert not p.muted  # turning it up unmutes
    p.setMaxVolume(1.0)
    p.setVolumeStep(0.05)


def test_pauses_when_the_device_playing_goes_away(make_player, clips):
    """Headphones unplugged, Bluetooth out of range: the music pauses rather than carry on out of the speakers
    (Settings → Playback, on by default). With it off, it carries on."""
    p = make_player()
    said = []
    p.notice.connect(said.append)
    assert p.pauseOnUnplug
    p.playList([clips[0], clips[1]], 0)
    assert wait_for(lambda: is_playing(p))
    p._out_id = b"headphones that were just unplugged"
    p._on_audio_outputs_changed()
    assert not is_playing(p) and said and "went away" in said[0]

    p.setPauseOnUnplug(False)
    p.play()
    assert wait_for(lambda: is_playing(p))
    p._out_id = b"headphones that were just unplugged"
    p._on_audio_outputs_changed()
    assert is_playing(p)
    p.setPauseOnUnplug(True)


def test_long_files_pick_up_where_they_were_left(make_player, clips, tmp_path, monkeypatch):
    import hallucinate.player as pm
    monkeypatch.setattr(pm, "LONG_FILE_S", 4)
    monkeypatch.setattr(pm, "LONG_PLACE_FROM_MS", 1000)
    monkeypatch.setattr(pm, "LONG_PLACE_TAIL_MS", 1000)
    book = track(encode(tmp_path / "book.flac", "flac", seconds=6, title="Book"), 50, 6)
    p = make_player()
    resumed = []
    p.resumedAt.connect(resumed.append)
    p.playList([dict(book), clips[0]], 0)
    assert wait_for(lambda: is_playing(p) and p.position > 100), p.error
    p.seek(3000)
    assert wait_for(lambda: p.position >= 2900)
    p.pause()
    assert 2900 <= json.loads((tmp_path / "places.json").read_text())[book["path"]] < 4000
    p.playList([dict(clips[0])], 0)  # something else, then the book again
    assert wait_for(lambda: is_playing(p))
    p.playList([dict(book)], 0)
    assert wait_for(lambda: resumed and is_playing(p) and p.position >= 2900), (resumed, p.position)
    assert not resumed[0] < 2900

    p.seek(200)  # started over: forgotten
    assert wait_for(lambda: 0 < p.position < 1000)
    p.pause()
    assert book["path"] not in json.loads((tmp_path / "places.json").read_text())
    p.playList([dict(clips[0])], 0)  # short songs are never kept
    assert wait_for(lambda: is_playing(p) and p.position > 300)
    p.pause()
    assert clips[0]["path"] not in json.loads((tmp_path / "places.json").read_text())


def test_picking_up_long_files_can_be_switched_off(make_player, tmp_path, monkeypatch):
    import hallucinate.player as pm
    monkeypatch.setattr(pm, "LONG_FILE_S", 4)
    monkeypatch.setattr(pm, "LONG_PLACE_FROM_MS", 1000)
    monkeypatch.setattr(pm, "LONG_PLACE_TAIL_MS", 1000)
    (tmp_path / "places.json").write_text('{"x": 5000}')
    book = track(encode(tmp_path / "book.flac", "flac", seconds=6, title="Book"), 50, 6)
    p = make_player()
    assert p.resumeLongFiles
    p.setResumeLongFiles(False)
    assert json.loads((tmp_path / "places.json").read_text()) == {}  # forgotten too
    p.playList([dict(book)], 0)
    assert wait_for(lambda: is_playing(p) and p.position > 100)
    p.seek(3000)
    assert wait_for(lambda: p.position >= 2900)
    p.pause()
    assert json.loads((tmp_path / "places.json").read_text()) == {}
    p.setResumeLongFiles(True)


def test_an_a_b_loop_plays_a_part_over_and_over(make_player, clips, tmp_path):
    song = track(encode(tmp_path / "riff.flac", "flac", seconds=6, title="Riff"), 60, 6)
    p = make_player(session=False)
    p.markLoop()  # nothing playing: nothing to mark
    assert p.loopA == -1 and not p.canLoop
    p.playList([dict(song), clips[0]], 0)
    assert wait_for(lambda: is_playing(p) and p.canLoop), p.error
    p.seek(1000)
    assert wait_for(lambda: p.position >= 1000)
    p.markLoop()
    a = p.loopA
    assert 900 <= a < 1600 and p.loopB == -1
    p.seek(2500)
    assert wait_for(lambda: p.position >= 2500)
    p.markLoop()
    assert p.loopB >= 2500
    assert wait_for(lambda: p.position < 2000, 4)  # back to A once B is reached
    assert wait_for(lambda: p.position >= 2000, 4)
    assert wait_for(lambda: p.position < 2000, 4)  # and again
    assert p.currentIndex == 0
    p.setLoop(4000, 10**9)  # B is kept short of the end, so it never runs into the next song
    assert p.loopB <= p.duration - 1000
    assert wait_for(lambda: p.position >= 4600, 4)
    assert wait_for(lambda: p.position < 4400, 4) and p.currentIndex == 0
    p.markLoop()  # once more: off
    assert p.loopA == -1 and p.loopB == -1
    p.setLoop(3000, 3100)  # too short to be a loop
    assert p.loopA == -1
    p.setLoop(500, 2000)
    p.next()  # a loop is in one song
    assert wait_for(lambda: p.currentIndex == 1)
    assert p.loopA == -1 and p.loopB == -1
