import numpy as np
import pytest

from hallucinate import eq

RATE = 44100


def sine(freq, seconds=1.0, ch=2):
    t = np.arange(int(RATE * seconds)) / RATE
    return np.repeat((0.2 * np.sin(2 * np.pi * freq * t))[:, None], ch, axis=1).astype(np.float32)


def level(x):
    return float(np.sqrt(np.mean(x[RATE // 4:-RATE // 4] ** 2)))


def run(gains, x, chunk=4096):
    p = eq.EqProcessor()
    p.configure(RATE, x.shape[1])
    p.set_gains(gains)
    return np.concatenate([p.process(x[i:i + chunk]) for i in range(0, len(x), chunk)])


def gains_with(band, db):
    g = [0.0] * 10
    g[band] = db
    return g


@pytest.mark.parametrize("freq,band", [(125, 2), (1000, 5), (8000, 8)])
def test_band_boost_and_cut(freq, band):
    x = sine(freq)
    base = level(x)
    # A boost is made by turning everything else down (see design_fir), so it's measured against a band
    # far away from it: +9 dB is 2.8x louder than that.
    far = sine(16000 if freq < 4000 else 62)
    boosted = level(run(gains_with(band, 9), x)) / base
    rest = level(run(gains_with(band, 9), far)) / level(far)
    cut = level(run(gains_with(band, -9), x)) / base
    assert 0.85 < boosted <= 1.02  # the boosted band itself never goes past where it was
    assert 2.4 < boosted / rest < 3.4  # +9 dB = 2.8x
    assert 0.25 < cut < 0.45  # -9 dB = 0.355x (a cut needs no making room)


def test_boost_cannot_clip():
    x = sine(62) * 5  # a full-scale bass tone (0.2 * 5 = 1.0 peak)
    out = run(gains_with(1, 12), x)
    assert float(np.abs(out[RATE // 4:-RATE // 4]).max()) <= 1.02


def test_other_bands_unaffected_and_flat_is_transparent():
    x = sine(1000)
    lowered = 10 ** (-12 / 20)  # what a +12 dB band boost turns the rest down by
    assert level(run(gains_with(0, 12), x)) / level(x) == pytest.approx(lowered, rel=0.1)
    assert level(run([0.0] * 10, x)) / level(x) == pytest.approx(1.0, abs=0.03)


def test_chunking_is_seamless():
    x = sine(440, 0.5)
    g = gains_with(4, 6)
    a, b = run(g, x, 1024), run(g, x, 7000)
    assert np.allclose(a, b, atol=1e-4)


def test_mono_and_presets_valid():
    assert run(gains_with(5, 6), sine(1000, 0.3, ch=1)).shape == (int(RATE * 0.3), 1)
    assert all(len(v) == len(eq.BANDS) for v in eq.PRESETS.values())


def test_crossfeed_mixes_a_softened_copy_of_the_other_channel():
    import numpy as np

    from hallucinate import eq

    rate = 44100
    t = np.arange(rate) / rate
    low = np.sin(2 * np.pi * 200 * t).astype(np.float32)
    high = np.sin(2 * np.pi * 8000 * t).astype(np.float32)
    cf = eq.Crossfeed("medium", rate)

    def run(left, right):
        x = np.stack([left, right], axis=1)
        out = np.concatenate([cf.process(x[i:i + 1024]) for i in range(0, len(x), 1024)])  # streamed in blocks
        cf.reset()
        return out

    bass = run(low, np.zeros_like(low))  # bass hard left: some reaches the right ear
    treble = run(high, np.zeros_like(high))  # treble hard left: hardly any does
    rms = lambda a: float(np.sqrt(np.mean(a[2000:] ** 2)))  # noqa: E731
    assert rms(bass[:, 1]) / rms(bass[:, 0]) == pytest.approx(10 ** (-6 / 20), rel=0.12)
    assert rms(treble[:, 1]) / rms(treble[:, 0]) < 0.08
    centre = run(low, low)  # a centred sound stays within 1 dB of its level
    assert 10 ** (-1 / 20) < rms(centre[:, 0]) / rms(low) <= 1.0
    assert np.allclose(cf.process(np.zeros((0, 2), np.float32)), 0)


def test_player_crossfeed_setting(qapp):
    from hallucinate import eq
    from hallucinate.player import Player

    player = Player()
    try:
        player.setEqEnabled(False)
        player.setCrossfeed("strong")
        assert player.crossfeed == "strong"
        assert all(v.tap is not None for v in player._voices)  # processing runs for crossfeed alone
        processor = player._voices[0].tap.processor
        assert not processor.eq_on and processor.eq_flat and processor.crossfeed.preset == "strong"
        player.setCrossfeed("nonsense")
        assert player.crossfeed == "off" and all(v.tap is None for v in player._voices)
        assert player.crossfeedPresets == ["off", *eq.CROSSFEED]
    finally:
        player.setCrossfeed("off")
        player.shutdown()


def test_equalizer_settings_follow_the_output_device(qapp, tmp_path, monkeypatch):
    from hallucinate import eq as eq_module
    from hallucinate import player as player_module

    if not eq_module.available():
        import pytest

        pytest.skip("needs numpy")
    current = {"key": "speakers"}
    monkeypatch.setattr(player_module.Player, "_current_device_key", lambda self: current["key"])
    p = player_module.Player(session_file=None)
    try:
        p.setEqPerDevice(True)
        p.setEqEnabled(True)
        p.setEqBand(0, 6.0)
        current["key"] = "headphones"  # the sound moves to headphones: a new device starts from what was in use
        p._switch_device_eq()
        p.setEqBand(0, -3.0)
        p.setEqEnabled(False)
        current["key"] = "speakers"
        p._switch_device_eq()
        assert p.eqEnabled and p.eqGains[0] == 6.0
        current["key"] = "headphones"
        p._switch_device_eq()
        assert not p.eqEnabled and p.eqGains[0] == -3.0
        p.setEqPerDevice(False)
    finally:
        p.shutdown()


def test_failed_tap_falls_back_to_the_direct_output_and_tries_again(qapp):
    # A tap whose sound device won't open plays nothing: the player then plays the sound directly (its own
    # output is otherwise kept muted for the tap) and says why, and a new source or seek tries the tap again.
    from PySide6.QtCore import QByteArray
    from PySide6.QtMultimedia import QAudioBuffer, QAudioFormat

    from hallucinate.player import Player

    player = Player(session_file=None)
    try:
        player.setVolume(0.5)
        player.setCrossfeed("light")
        voice = player._voices[0]
        tap = voice.tap
        assert tap is not None and voice.audio.volume() == 0.0

        def broken(rate, channels):
            raise RuntimeError("no usable audio output device")

        tap._open = broken
        fmt = QAudioFormat()
        fmt.setSampleRate(44100)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        tap._on_buffer(QAudioBuffer(QByteArray(bytes(4096)), fmt))
        assert tap.failed
        assert voice.audio.volume() > 0  # heard directly meanwhile
        assert "equalizer" in player.error.lower()
        tap.reset()  # a seek or a new source: try the tap again
        assert not tap.failed and voice.audio.volume() == 0.0 and player.error == ""
    finally:
        player.setCrossfeed("off")
        player.shutdown()


def test_mono_and_balance():
    p = eq.EqProcessor()
    p.eq_on = False
    p.configure(RATE, 2)
    assert p.flat
    x = np.stack([np.full(64, 0.4, np.float32), np.full(64, -0.2, np.float32)], axis=1)
    p.set_channels(True, 0.0)
    assert not p.flat
    assert np.allclose(p.process(x), 0.1)  # both sides: (0.4 - 0.2) / 2
    p.set_channels(False, 0.25)  # a quarter to the right: the left is turned down by a quarter
    out = p.process(x)
    assert np.allclose(out[:, 0], 0.3) and np.allclose(out[:, 1], -0.2)
    p.set_channels(False, -1.0)  # left only
    out = p.process(x)
    assert np.allclose(out[:, 0], 0.4) and np.allclose(out[:, 1], 0.0)
    assert np.allclose(x[:, 1], -0.2)  # (the samples it was given are left as they were)
    p.set_channels(True, 5)  # clamped
    assert p.balance == 1.0
    one = np.full((16, 1), 0.5, np.float32)  # a one-channel song is left as it is
    assert np.allclose(p.process(one), 0.5)
    p.set_channels(False, 0.0)
    assert p.flat


def test_player_mono_and_balance_settings(qapp):
    from hallucinate.player import Player

    player = Player()
    try:
        player.setEqEnabled(False)
        player.setCrossfeed("off")
        assert all(v.tap is None for v in player._voices)
        player.setBalance(-40)
        assert player.balance == -40
        assert all(v.tap is not None for v in player._voices)  # processing runs for the balance alone
        processor = player._voices[0].tap.processor
        assert processor.balance == pytest.approx(-0.4) and not processor.mono
        player.setMonoSound(True)
        assert player.monoSound and processor.mono
        stages = {st["key"]: st for st in player.signalPath["stages"]} if player.hasTrack else None
        assert stages is None or "channels" in stages
        assert player.cast_sound({})["mono"] and player.cast_sound({})["balance"] == pytest.approx(-0.4)
        player.setBalance(2)  # near the middle is the middle
        assert player.balance == 0
        player.setBalance(500)
        assert player.balance == 100
        player.setBalance(0)
        player.setMonoSound(False)
        assert all(v.tap is None for v in player._voices)
    finally:
        player.setBalance(0)
        player.setMonoSound(False)
        player.shutdown()


def test_the_signal_path_names_mono_and_balance():
    from hallucinate import signalpath

    track = {"codec": "FLAC", "sample_rate": 44100}
    keys = [st["key"] for st in signalpath.describe(track)["stages"]]
    assert "channels" not in keys
    path = signalpath.describe(track, mono=True, balance=-30)
    stage = next(st for st in path["stages"] if st["key"] == "channels")
    assert stage["active"] and "Mono" in stage["detail"] and "30% left" in stage["detail"]
    assert not path["untouched"]
    cast = signalpath.describe(track, balance=20, cast={"device": "Kitchen", "sent": "processed"})
    assert any(st["key"] == "channels" for st in cast["stages"])


@pytest.mark.parametrize("speed", [0.5, 1.5, 2.0, 3.0])
def test_a_change_of_speed_keeps_the_pitch(speed):
    """Sound through our own processing comes in at the speed it's played; it goes out in time, at its pitch."""
    seconds = 4
    t = np.arange(RATE * seconds) / RATE
    x = np.stack([0.3 * np.sin(2 * np.pi * 440 * t)] * 2, axis=1).astype(np.float32)
    ts = eq.TimeStretch(RATE, speed)
    y = np.concatenate([ts.process(x[i:i + 1000]) for i in range(0, len(x), 1000)])
    assert len(y) == pytest.approx(len(x) / speed, rel=0.04)
    seg = y[RATE // 2: RATE // 2 + 16384, 0]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    assert np.argmax(spec) * RATE / len(seg) == pytest.approx(440, abs=4)  # the same note, not higher or lower
    assert float(np.sqrt(np.mean(seg ** 2))) == pytest.approx(0.3 / np.sqrt(2), rel=0.03)  # and as loud
    assert float(np.max(np.abs(np.diff(seg)))) <= 0.3 * 2 * np.pi * 440 / RATE * 1.05  # no clicks
    ts.reset()
    assert ts.process(np.zeros((0, 2), np.float32)).shape == (0, 2)


def test_the_tap_follows_the_speed(qapp):
    from hallucinate.player import Player

    player = Player()
    try:
        player.setEqEnabled(False)
        player.setBalance(-20)  # (our own processing on)
        player.setSpeed(1.5)
        assert all(v.tap is not None and v.tap.speed == 1.5 for v in player._voices)
        tap = player._voices[0].tap
        data = np.zeros((44100, 2), np.float32)
        assert len(tap._in_time(data, 44100)) < 44100 * 0.75  # (a second at 1.5× is two thirds of one)
        player.setSpeed(1.0)
        assert tap.speed == 1.0 and tap._in_time(data, 44100) is data
    finally:
        player.setSpeed(1.0)
        player.setBalance(0)
        player.shutdown()
