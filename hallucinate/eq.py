"""10-band equalizer.

Qt Multimedia has no audio effects, so when the equalizer is on the decoder output is tapped with a
QAudioBufferOutput (the QMediaPlayer's own output is muted), filtered with a linear-phase FIR in numpy, and
played through a QAudioSink. The DSP part is pure numpy and independent of Qt."""
import logging

try:
    import numpy as np
except ImportError:  # the equalizer is optional
    np = None

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudioBufferOutput, QAudioFormat, QAudioSink, QMediaDevices

logger = logging.getLogger(__name__)

BANDS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
PRESETS = {
    "Flat": [0] * 10,
    "Bass boost": [6, 5, 4, 2, 0, 0, 0, 0, 0, 0],
    "Treble boost": [0, 0, 0, 0, 0, 1, 2, 4, 5, 6],
    "Vocal": [-2, -2, -1, 1, 3, 3, 2, 1, 0, -1],
    "Rock": [5, 4, 2, 0, -1, -1, 1, 3, 4, 5],
    "Pop": [-1, 1, 3, 4, 3, 0, -1, -1, 1, 2],
    "Jazz": [3, 2, 1, 2, -2, -2, 0, 1, 2, 3],
    "Classical": [4, 3, 3, 2, -1, -1, 0, 2, 3, 4],
    "Electronic": [5, 4, 1, 0, -2, 2, 1, 1, 4, 5],
    "Loudness": [6, 4, 0, 0, -1, 0, -1, 0, 4, 2],
}
# The presets' names as people read them (the keys above stay English: they're saved in settings and sent by the
# web remote). Listed for the translation catalogues; player.eqPresetLabel looks them up.
from PySide6.QtCore import QT_TRANSLATE_NOOP  # noqa: E402

_LABELS = [QT_TRANSLATE_NOOP("Equalizer", "Flat"), QT_TRANSLATE_NOOP("Equalizer", "Bass boost"),
           QT_TRANSLATE_NOOP("Equalizer", "Treble boost"), QT_TRANSLATE_NOOP("Equalizer", "Vocal"),
           QT_TRANSLATE_NOOP("Equalizer", "Rock"), QT_TRANSLATE_NOOP("Equalizer", "Pop"),
           QT_TRANSLATE_NOOP("Equalizer", "Jazz"), QT_TRANSLATE_NOOP("Equalizer", "Classical"),
           QT_TRANSLATE_NOOP("Equalizer", "Electronic"), QT_TRANSLATE_NOOP("Equalizer", "Loudness")]
MAX_GAIN_DB = 12.0
TAPS = 4097


def available():
    return np is not None


FILTER_TAIL = 8192  # samples of a parametric filter's response kept (its ringing in the deep bass dies out sooner)


def biquad(kind, fc, gain, q, rate):
    """(b, a) of an Equalizer APO / RBJ cookbook filter: "PK" peaking, "LSC" low shelf, "HSC" high shelf."""
    a_ = 10 ** (gain / 40)
    w0 = 2 * np.pi * min(fc, rate * 0.499) / rate
    alpha = np.sin(w0) / (2 * q)
    cos = np.cos(w0)
    if kind == "PK":
        b = (1 + alpha * a_, -2 * cos, 1 - alpha * a_)
        a = (1 + alpha / a_, -2 * cos, 1 - alpha / a_)
    elif kind == "LSC":
        s = 2 * np.sqrt(a_) * alpha
        b = (a_ * ((a_ + 1) - (a_ - 1) * cos + s), 2 * a_ * ((a_ - 1) - (a_ + 1) * cos),
             a_ * ((a_ + 1) - (a_ - 1) * cos - s))
        a = ((a_ + 1) + (a_ - 1) * cos + s, -2 * ((a_ - 1) + (a_ + 1) * cos), (a_ + 1) + (a_ - 1) * cos - s)
    elif kind == "HSC":
        s = 2 * np.sqrt(a_) * alpha
        b = (a_ * ((a_ + 1) + (a_ - 1) * cos + s), -2 * a_ * ((a_ - 1) + (a_ + 1) * cos),
             a_ * ((a_ + 1) + (a_ - 1) * cos - s))
        a = ((a_ + 1) - (a_ - 1) * cos + s, 2 * ((a_ - 1) - (a_ + 1) * cos), (a_ + 1) - (a_ - 1) * cos - s)
    else:
        return (1.0, 0.0, 0.0), (1.0, 0.0, 0.0)
    return tuple(x / a[0] for x in b), tuple(x / a[0] for x in a)


def parametric_response(filters, rate, n):
    """The exact complex response, at the n-point FFT's frequencies, of a chain of parametric filters (the ones
    switched on): what an IIR filter bank like Equalizer APO does, magnitude and phase."""
    w = 2 * np.pi * np.fft.rfftfreq(n, 1.0 / rate) / rate
    z1, z2 = np.exp(-1j * w), np.exp(-2j * w)
    h = np.ones_like(w, dtype=complex)
    for f in filters or []:
        if not f.get("on", True):
            continue
        b, a = biquad(f["type"], f["fc"], f["gain"], f["q"], rate)
        h *= (b[0] + b[1] * z1 + b[2] * z2) / (a[0] + a[1] * z1 + a[2] * z2)
    return h


def filters_curve(filters, points=160, rate=48000):
    """The filters' response as [[freq, dB], …], log-spaced 20 Hz – 20 kHz (for drawing)."""
    n = 1 << 15
    freqs = 20 * (1000 ** (np.arange(points) / (points - 1)))
    grid = np.fft.rfftfreq(n, 1.0 / rate)
    mag = 20 * np.log10(np.maximum(np.abs(parametric_response(filters, rate, n)), 1e-9))
    return [[round(float(f), 2), round(float(g), 3)] for f, g in zip(freqs, np.interp(freqs, grid, mag))]


def design_fir(gains_db, rate, taps=TAPS, curve=None, filters=None):
    """The equalizer's FIR: the band gains as a linear-phase filter (log-frequency interpolation), with a headphone
    correction under them.

    `curve` is a correction as [[freq, dB], ...] (a GraphicEQ profile), added to the bands' magnitude. `filters`
    is a parametric profile's filters ({"type", "fc", "gain", "q", "on"}): their exact response, phase and all,
    is applied as the causal filters they are, convolved onto the bands' filter, so the correction is the one
    its makers measured rather than an approximation of it.
    The whole response is lowered by its largest boost, so a boosted band (or the correction) can't push a
    loud recording past full scale and clip: boosting the bass turns everything else down instead."""
    n = 16384
    freqs = np.fft.rfftfreq(n, 1.0 / rate)
    logf = np.log10(np.maximum(freqs, 1.0))
    centers = np.log10(np.array(BANDS, dtype=float))
    gains = np.clip(np.array(gains_db, dtype=float), -MAX_GAIN_DB, MAX_GAIN_DB)
    mag_db = np.interp(logf, centers, gains)
    if curve:
        pts = np.array(curve, dtype=float)
        mag_db = mag_db + np.interp(logf, np.log10(pts[:, 0]), pts[:, 1])
    audible = (freqs >= 20) & (freqs <= 20000)
    active = [f for f in (filters or []) if f.get("on", True)]
    if active:
        # headroom from the combined response (the bands and the filters together)
        both = mag_db + 20 * np.log10(np.maximum(np.abs(parametric_response(active, rate, n)), 1e-9))
        mag_db -= max(0.0, float(both[audible].max()))
    else:
        mag_db -= max(0.0, float(mag_db[audible].max()))
    mag = 10 ** (mag_db / 20)
    impulse = np.fft.fftshift(np.fft.irfft(mag, n))
    mid = n // 2
    h = impulse[mid - taps // 2: mid + taps // 2 + 1] * np.hanning(taps)
    if active:
        # the filters' own impulse response (causal, as an IIR filter's is), its far tail faded out
        big = 1 << 17
        tail = np.fft.irfft(parametric_response(active, rate, big), big)[:FILTER_TAIL]
        fade = FILTER_TAIL // 8
        tail[-fade:] *= np.hanning(2 * fade)[fade:]
        h = np.convolve(h, tail)
    return h.astype(np.float32)


# Crossfeed for headphones: each ear also hears the other channel, a little later and with its highs rolled off,
# as it would from speakers. (cut-off Hz, feed level dB), after Linkwitz and Meier's designs.
CROSSFEED = {"light": (650, -9.5), "medium": (700, -6.0), "strong": (700, -4.5)}
CROSSFEED_DELAY_S = 0.0003  # about the extra path to the far ear


class Crossfeed:
    """Streaming crossfeed for stereo float frames: out = (direct + level * lowpass(delay(other))) / (1 + level)."""

    def __init__(self, preset="medium", rate=44100):
        self.preset = preset
        self.rate = rate
        self._kernel = None
        self._tail = None

    def configure(self, preset, rate):
        if (preset, rate) != (self.preset, self.rate):
            self.preset, self.rate = preset, rate
            self._kernel = None
            self._tail = None

    def reset(self):
        self._tail = None

    @property
    def level(self):
        return 10 ** (CROSSFEED.get(self.preset, CROSSFEED["medium"])[1] / 20)

    def _build(self):
        cutoff = CROSSFEED.get(self.preset, CROSSFEED["medium"])[0]
        a = float(np.exp(-2 * np.pi * cutoff / self.rate))  # one-pole low-pass as a decaying impulse
        delay = int(round(CROSSFEED_DELAY_S * self.rate))
        length = delay + max(8, int(np.ceil(np.log(1e-4) / np.log(a))))
        k = np.zeros(length, dtype=np.float32)
        n = np.arange(length - delay)
        k[delay:] = (1 - a) * a ** n
        self._kernel = k

    def process(self, samples):
        """samples: float32 (frames, 2) -> crossfed (frames, 2)."""
        if samples.ndim != 2 or samples.shape[1] != 2 or samples.shape[0] == 0:
            return samples
        if self._kernel is None:
            self._build()
        k = self._kernel
        if self._tail is None:
            self._tail = np.zeros((len(k) - 1, 2), dtype=np.float32)
        x = np.concatenate([self._tail, samples], axis=0)
        self._tail = x[-(len(k) - 1):].copy()
        frames = samples.shape[0]
        left = np.convolve(x[:, 1], k, mode="valid")[-frames:]   # right channel, heard on the left
        right = np.convolve(x[:, 0], k, mode="valid")[-frames:]
        g = self.level
        out = np.empty_like(samples)
        out[:, 0] = (samples[:, 0] + g * left) / (1 + g)
        out[:, 1] = (samples[:, 1] + g * right) / (1 + g)
        return out


class TimeStretch:
    """Streaming change of speed that keeps the pitch (WSOLA): overlapping windows of the input are laid down at a
    steady pace, each one taken from where it best continues the one before, so a song played faster isn't
    higher. Qt does this itself for sound it plays; sound that goes through our own processing comes in at the
    speed it's played (more samples a second at 1.5×), so it's brought back to time here."""

    WINDOW_S = 0.046  # long enough for music's low notes, short enough that speech stays crisp

    def __init__(self, rate=44100, speed=1.0):
        self.speed = float(speed)
        self.rate = 0
        self.configure(rate)

    def configure(self, rate):
        if rate == self.rate:
            return
        self.rate = int(rate)
        n = max(256, int(round(self.WINDOW_S * self.rate)) // 2 * 2)
        self.n, self.hop, self.delta = n, n // 2, n // 4
        self.window = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / n)).astype(np.float32)  # (sums to 1 at n/2)
        self.reset()

    def reset(self):
        self._in = None  # input not used yet, (frames, channels)
        self._pos = 0.0  # where the next window would start without searching, in _in
        self._ola = None  # output being overlapped, n frames
        self._template = None  # how the last window carries on in the input: what the next should look like

    def process(self, samples):
        """samples: float32 (frames, channels) as they come -> what to play in their time (any number of frames)."""
        if samples.ndim != 2 or samples.shape[0] == 0:
            return samples
        ch = samples.shape[1]
        if self._in is None or self._in.shape[1] != ch:
            self._in = np.zeros((0, ch), dtype=np.float32)
            self._ola = np.zeros((self.n, ch), dtype=np.float32)
            self._pos, self._template = float(self.delta), None
            self._in = np.zeros((self.delta, ch), dtype=np.float32)  # (room to search back from the very start)
        self._in = np.concatenate([self._in, samples.astype(np.float32, copy=False)], axis=0)
        n, hop, delta = self.n, self.hop, self.delta
        out = []
        while True:
            base = int(self._pos)
            if base + delta + n + hop > len(self._in):
                break
            start = base
            if self._template is not None:
                region = self._in[base - delta: base + delta + n].mean(axis=1)
                tmpl = self._template
                corr = np.correlate(region, tmpl, mode="valid")
                energy = np.sqrt(np.convolve(region * region, np.ones(n, dtype=np.float32), mode="valid")) + 1e-9
                start = base - delta + int(np.argmax(corr / energy))
            frame = self._in[start: start + n] * self.window[:, None]
            self._ola += frame
            out.append(self._ola[:hop].copy())
            self._ola = np.concatenate([self._ola[hop:], np.zeros((hop, ch), dtype=np.float32)], axis=0)
            self._template = self._in[start + hop: start + hop + n].mean(axis=1)
            self._pos += hop * self.speed
            drop = int(self._pos) - delta
            if drop > 0:
                self._in = self._in[drop:]
                self._pos -= drop
        if not out:
            return np.zeros((0, ch), dtype=np.float32)
        return np.concatenate(out, axis=0)


class EqProcessor:
    """Streaming overlap-save FIR filter for interleaved PCM, then optional crossfeed, then mono and balance."""

    def __init__(self):
        self.gains = [0.0] * 10
        self.eq_on = True
        self.crossfeed = None  # a Crossfeed, or None
        self.mono = False  # both sides the same: (left + right) / 2 (for one ear, one earbud, speakers far apart)
        self.balance = 0.0  # -1 (left only) … 0 (even) … 1 (right only): the other side is turned down
        self.curve = None
        self.filters = None
        self.rate = 44100
        self.channels = 2
        self._h = None
        self._tail = None
        self._cache = {}

    @property
    def eq_flat(self):
        return not self.eq_on or (not self.curve and not any(f.get("on", True) for f in self.filters or [])
                                   and not any(abs(g) > 0.01 for g in self.gains))

    @property
    def channels_flat(self):
        return not self.mono and abs(self.balance) < 1e-3

    @property
    def flat(self):
        return self.eq_flat and self.crossfeed is None and self.channels_flat

    def set_channels(self, mono, balance):
        """Mono on or off, and the balance (-1 … 1; see __init__)."""
        self.mono = bool(mono)
        self.balance = min(max(float(balance), -1.0), 1.0)

    def set_crossfeed(self, preset):
        """"" or "off" turns it off; otherwise one of CROSSFEED."""
        if preset in CROSSFEED:
            if self.crossfeed is None:
                self.crossfeed = Crossfeed(preset, self.rate)
            else:
                self.crossfeed.configure(preset, self.rate)
        else:
            self.crossfeed = None

    def configure(self, rate, channels):
        if (rate, channels) != (self.rate, self.channels):
            self.rate, self.channels = rate, channels
            self._h = None
        if self.crossfeed is not None:
            self.crossfeed.configure(self.crossfeed.preset, rate)
        self.reset()

    def set_gains(self, gains):
        self.gains = [float(g) for g in gains]
        self._h = None

    def set_curve(self, curve):
        self.curve = curve or None
        self._h = None

    def set_filters(self, filters):
        """A parametric headphone profile's filters (see design_fir), or None."""
        self.filters = [dict(f) for f in filters] if filters else None
        self._h = None

    def reset(self):
        self._tail = None
        if self.crossfeed is not None:
            self.crossfeed.reset()

    def _kernel(self, nfft):
        if self._h is None:
            self._h = design_fir(self.gains, self.rate, curve=self.curve, filters=self.filters)
            self._cache = {}
        spec = self._cache.get(nfft)
        if spec is None:
            spec = np.fft.rfft(self._h, nfft)
            self._cache[nfft] = spec
        return spec

    def process(self, samples):
        """samples: float32 array (frames, channels) in [-1, 1] -> filtered array of the same shape."""
        out = samples if self.eq_flat else self._equalize(samples)
        if self.crossfeed is not None:
            out = self.crossfeed.process(out)
        return out if self.channels_flat else self._channels(out)

    def _channels(self, samples):
        """Mono, then balance, for stereo sound (a song with one channel, or more than two, is left as it is)."""
        if samples.ndim != 2 or samples.shape[1] != 2 or samples.shape[0] == 0:
            return samples
        out = samples.copy()
        if self.mono:
            out[:, 0] = out[:, 1] = samples.mean(axis=1)
        if self.balance > 0:
            out[:, 0] *= 1.0 - self.balance
        elif self.balance < 0:
            out[:, 1] *= 1.0 + self.balance
        return out

    def _equalize(self, samples):
        frames = samples.shape[0]
        if frames == 0:
            return samples
        if self._h is None:
            self._kernel(1 << int(np.ceil(np.log2(TAPS))))  # (designs it: its length sets the overlap)
        taps = len(self._h)
        overlap = taps - 1
        if self._tail is None or self._tail.shape[0] != overlap or self._tail.shape[1] != samples.shape[1]:
            self._tail = np.zeros((overlap, samples.shape[1]), dtype=np.float32)
        x = np.concatenate([self._tail, samples], axis=0)
        self._tail = x[-overlap:].copy()
        nfft = 1 << int(np.ceil(np.log2(x.shape[0] + taps)))
        spec = self._kernel(nfft)
        y = np.fft.irfft(np.fft.rfft(x, nfft, axis=0) * spec[:, None], nfft, axis=0)
        # Output is delayed by the filter's group delay (TAPS // 2 samples), a constant ~46 ms.
        return y[overlap: overlap + frames].astype(np.float32)


_FORMATS = {
    QAudioFormat.SampleFormat.UInt8: ("u1", lambda a: (a.astype(np.float32) - 128) / 128),
    QAudioFormat.SampleFormat.Int16: ("<i2", lambda a: a.astype(np.float32) / 32768),
    QAudioFormat.SampleFormat.Int32: ("<i4", lambda a: a.astype(np.float32) / 2147483648),
    QAudioFormat.SampleFormat.Float: ("<f4", lambda a: a.astype(np.float32)),
}


class _Later(Exception):
    """The output can't be opened just yet (exclusive mode, still playing the song before): keep the sound."""


class EqTap(QObject):
    """Per-voice tap: receives decoded buffers, filters them and plays them on its own QAudioSink.

    If its sink can't be opened (or the filtering fails) it gives up until the next reset (a seek or a new
    source) and says so with `failedChanged`, so the player can play the sound directly meanwhile instead of
    keeping its own output muted for a tap that plays nothing."""

    failedChanged = Signal(str)  # why it gave up; "" when it's trying again
    opened = Signal(int)  # the sample rate its sound output was opened at

    def __init__(self, processor, parent=None, passthrough=False):
        super().__init__(parent)
        self.output = QAudioBufferOutput(self)
        self.output.audioBufferReceived.connect(self._on_buffer)
        self.processor = processor
        # bit-perfect: the decoded samples go out exactly as they came, in their own format (24-bit stays 24-bit,
        # nothing filtered); the sound output is opened at the song's own rate, format and channels
        self.passthrough = passthrough
        # DSD (see dsd.py): what FFmpeg decodes it to is low-passed and brought down to `dsd_rate` (the rate chosen
        # in Settings) before anything else; set by the player for the song its voice holds
        self.dsd = False
        self.dsd_rate = 0
        self._dsd = None
        self._no_float = False  # the output refused 32-bit float
        # bit-perfect on Windows: the output taken in exclusive mode (wasapi.py), at the song's own format
        self.exclusive = False
        self.exclusive_open = False
        self.exclusive_error = ""
        self.volume = 1.0
        # the playback speed: what comes in is the song at that speed (1.5× the samples a second), brought back to
        # time keeping its pitch (TimeStretch); 1 leaves it as it is
        self.speed = 1.0
        self._stretch = None
        self.failed = False
        self.device = None  # QAudioDevice; None plays on the system default
        self._sink = None
        self._io = None
        self._fmt = None
        self._pending = bytearray()
        self._suspended = True
        self._timer = QTimer(self)
        self._timer.setInterval(10)
        self._timer.timeout.connect(self._drain)
        self._retry = QTimer(self, singleShot=True, interval=30, timeout=self._retry_open)
        self._want = None

    def _open(self, rate, channels, sample_format=None):
        fmt = QAudioFormat()
        fmt.setSampleRate(rate)
        fmt.setChannelCount(channels)
        fmt.setSampleFormat(sample_format if sample_format is not None else QAudioFormat.SampleFormat.Int16)
        device = self.device
        if device is None or device.isNull():
            device = QMediaDevices.defaultAudioOutput()
        if self.exclusive and self.passthrough and self._open_exclusive(rate, channels, fmt):
            return
        if device.isNull() or not device.isFormatSupported(fmt):
            raise RuntimeError("no usable audio output device")
        self._close()
        self._sink = QAudioSink(device, fmt, self)
        self._sink.setBufferSize(rate * channels * fmt.bytesPerSample() // 4)  # ~250 ms
        self._sink.setVolume(self.volume)
        self._io = self._sink.start()
        self._fmt = (rate, channels, fmt.sampleFormat())
        self.processor.configure(rate, channels)
        if self._suspended:
            self._sink.suspend()
        self._timer.start()
        self.opened.emit(rate)

    def _open_exclusive(self, rate, channels, fmt):
        """The output in exclusive mode (Windows; see wasapi.py). False when it can't be had: the shared output
        is used instead, and `exclusive_error` says why."""
        from . import wasapi

        kept = bytes(self._pending)  # (sound held while the output was busy: it's still to play)
        self._close()
        self._pending += kept
        try:
            sink = wasapi.open_writer(wasapi.device_id(self.device), rate, channels,
                                      wasapi.sample_kind(fmt.sampleFormat()))
        except wasapi.Busy:
            raise _Later() from None  # (the song before, at another rate, is still playing out)
        except RuntimeError as e:
            self.exclusive_error = str(e)
            self.exclusive_open = False
            return False
        self.exclusive_error, self.exclusive_open = "", True
        self._sink = sink
        sink.setVolume(self.volume)
        self._io = sink.start()
        self._fmt = (rate, channels, fmt.sampleFormat())
        self.processor.configure(rate, channels)
        if self._suspended:
            sink.suspend()
        else:
            sink.resume()
        self._timer.start()
        self.opened.emit(rate)
        return True

    def _close(self):
        self.exclusive_open = False
        self._timer.stop()
        if self._sink is not None:
            self._sink.stop()
            self._sink.deleteLater()
        self._sink = self._io = None
        self._pending.clear()

    def _on_buffer(self, buf):
        fmt = buf.format()
        if not buf.isValid() or fmt.channelCount() <= 0 or self.failed:
            return
        spec = _FORMATS.get(fmt.sampleFormat())
        if spec is None:
            return
        try:
            if self.dsd and fmt.sampleRate() >= 176400:  # (DSD as FFmpeg decodes it: see dsd.py)
                self._on_dsd(buf, fmt, spec)
                return
            if self.passthrough:
                want = (fmt.sampleRate(), fmt.channelCount(), fmt.sampleFormat())
                if self._fmt != want or self._sink is None:
                    if self._want != want:
                        self._pending.clear()  # (sound held for another format that never got to play)
                    self._want = want
                    try:
                        self._open(*want)
                    except _Later:
                        self._pending += bytes(buf.constData())[:buf.byteCount()]  # kept until it can play
                        self._retry.start()
                        return
                self._pending += bytes(buf.constData())[:buf.byteCount()]  # exactly as decoded
                self._drain()
                return
            if self._fmt != (fmt.sampleRate(), fmt.channelCount(), QAudioFormat.SampleFormat.Int16) or self._sink is None:
                self._open(fmt.sampleRate(), fmt.channelCount())
            raw = np.frombuffer(buf.constData(), dtype=spec[0], count=buf.sampleCount())
            data = self._in_time(spec[1](raw).reshape(-1, fmt.channelCount()), fmt.sampleRate())
            if not self.processor.flat:
                data = self.processor.process(data)
            out = (np.clip(data, -1.0, 1.0) * 32767).astype("<i2")
        except Exception as exc:  # noqa: BLE001
            self._give_up(exc)
            return
        self._pending += out.tobytes()
        self._drain()

    def _retry_open(self):
        if self._want is None or self._sink is not None or self.failed:
            return
        try:
            self._open(*self._want)
        except _Later:
            self._retry.start()
            return
        except Exception as exc:  # noqa: BLE001
            self._give_up(exc)
            return
        self._drain()

    def _give_up(self, exc):
        logger.warning("Equalizer disabled: %s", exc)
        self.failed = True
        self._close()
        self._fmt = None  # opened afresh when it tries again
        self.failedChanged.emit(str(exc) or type(exc).__name__)

    def _on_dsd(self, buf, fmt, spec):
        """A DSD song: converted to PCM at the chosen rate (dsd.py), then processed as any song would be (or,
        bit-perfect, sent on as it comes out of the conversion). Played as 32-bit float where the output takes it,
        so the conversion's resolution isn't cut to 16 bits."""
        from . import dsd

        rate, channels = fmt.sampleRate(), fmt.channelCount()
        out_rate = dsd.output_rate(rate, self.dsd_rate)
        conv = self._dsd
        if conv is None or (conv.in_rate, conv.channels, conv.out_rate) != (rate, channels, out_rate):
            conv = self._dsd = dsd.Converter(rate, channels, out_rate)
        try:
            raw = np.frombuffer(buf.constData(), dtype=spec[0], count=buf.sampleCount())
            data = conv.process(spec[1](raw).reshape(-1, channels))
            if not self.passthrough:
                data = self._in_time(data, out_rate)
            float_fmt = (out_rate, channels, QAudioFormat.SampleFormat.Float)
            int16_fmt = (out_rate, channels, QAudioFormat.SampleFormat.Int16)
            if self._sink is None or (self._fmt != float_fmt and not (self._fmt == int16_fmt and self._no_float)):
                try:
                    self._open(*float_fmt)
                    self._no_float = False
                except RuntimeError:
                    self._open(*int16_fmt)  # (an output that only takes 16-bit)
                    self._no_float = True
            if not self.passthrough and not self.processor.flat:
                data = self.processor.process(data)
            if self._fmt[2] == QAudioFormat.SampleFormat.Float:
                out = (data if self.passthrough else np.clip(data, -1.0, 1.0)).astype("<f4")
            else:
                out = (np.clip(data, -1.0, 1.0) * 32767).astype("<i2")
        except Exception as exc:  # noqa: BLE001
            self._give_up(exc)
            return
        self._pending += out.tobytes()
        self._drain()

    def _in_time(self, data, rate):
        """`data` played at self.speed, kept at its pitch (see TimeStretch); as it is at normal speed."""
        if abs(self.speed - 1.0) < 1e-3:
            return data
        if self._stretch is None:
            self._stretch = TimeStretch(rate, self.speed)
        self._stretch.speed = self.speed
        self._stretch.configure(rate)
        return self._stretch.process(data)

    def setSpeed(self, speed):
        speed = float(speed)
        if speed != self.speed:
            self.speed = speed
            if self._stretch is not None:
                self._stretch.speed = speed

    def setDsd(self, on, rate):
        """The song this tap plays is DSD (or not), converted to `rate` (dsd.RATES)."""
        on, rate = bool(on), int(rate or 0)
        if (on, rate) != (self.dsd, self.dsd_rate):
            self.dsd, self.dsd_rate = on, rate
            if self._dsd is not None:
                self._dsd.reset()

    def _drain(self):
        if self.exclusive_open and self._sink is not None and self._sink.error:
            self._give_up(RuntimeError(self._sink.error))  # (the output went away, or was taken by another app)
            return
        if self._io is None or not self._pending:
            return
        free = self._sink.bytesFree()
        if free > 0:
            n = self._io.write(bytes(self._pending[:free]))
            if n > 0:
                del self._pending[:n]

    def setDevice(self, device, force=False):
        """Switch output device; the sink is reopened on the next decoded buffer."""
        if not force and self.device is not None and device is not None and self.device == device:
            return
        self.device = device
        if self._sink is not None:
            self._close()
            self._fmt = None

    def setVolume(self, v):
        self.volume = v
        if self._sink is not None:
            self._sink.setVolume(v)

    def setRunning(self, running):
        self._suspended = not running
        if self._sink is None:
            return
        if running:
            self._sink.resume()
        else:
            self._sink.suspend()

    def reset(self):
        """Drop buffered audio (seek, new source). A tap that gave up tries again from here."""
        self._pending.clear()
        if self.failed:
            self.failed = False
            self.failedChanged.emit("")
        self.processor.reset()
        if self._dsd is not None:
            self._dsd.reset()
        if self._stretch is not None:
            self._stretch.reset()
        if self._sink is not None:
            self._sink.reset()
            self._io = self._sink.start()
            if self._suspended:
                self._sink.suspend()

    def close(self):
        self._close()
        self._fmt = None
