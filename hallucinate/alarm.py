"""The wake-up alarm: a playlist (or Liked Songs) starts at a time you choose, on the days you choose, fading in
from silence. Off until you switch it on (Settings → Playback). It rings only while Hallucinate is open and the
computer is awake: nothing here can wake a sleeping computer, and an alarm missed by more than a few minutes
(the computer was asleep) stays quiet rather than going off late."""
import datetime
import logging
import time

from PySide6.QtCore import Property, QObject, QSettings, QTimer, Signal, Slot

logger = logging.getLogger(__name__)

LATE_S = 5 * 60  # an alarm this late (the computer was asleep, say) still rings; later, it doesn't
START_GRACE_S = 15  # how long the playlist has to start before the alarm says it had nothing to play
DEFAULT_TIME = "07:00"
DEFAULT_FADE = 60
WEEKDAYS = (0, 1, 2, 3, 4)


def parse_time(text):
    """(hour, minute) from "H:MM" / "HH:MM", or None."""
    try:
        h, m = str(text).strip().split(":")
        h, m = int(h), int(m)
    except (ValueError, AttributeError):
        return None
    return (h, m) if 0 <= h < 24 and 0 <= m < 60 else None


def clean_days(days):
    """Weekdays (0 Monday … 6 Sunday), each once and in order, from whatever settings kept."""
    if isinstance(days, str):
        days = days.split(",")
    out = set()
    for d in days if isinstance(days, (list, tuple)) else [days]:
        try:
            d = int(d)
        except (TypeError, ValueError):
            continue
        if 0 <= d <= 6:
            out.add(d)
    return sorted(out)


def next_ring(now, hhmm, days):
    """When the alarm next goes off after `now` (a datetime), or None when it can't (no days or no time)."""
    at = parse_time(hhmm)
    days = clean_days(days)
    if at is None or not days:
        return None
    for ahead in range(8):
        day = (now + datetime.timedelta(days=ahead)).date()
        if day.weekday() not in days:
            continue
        ring = datetime.datetime.combine(day, datetime.time(*at))
        if ring > now:
            return ring
    return None


def due(now, hhmm, days, last_rang):
    """The time it should ring now (within LATE_S of it, on one of its days, not already rung for it), or None."""
    at = parse_time(hhmm)
    if at is None or now.weekday() not in clean_days(days):
        return None
    ring = datetime.datetime.combine(now.date(), datetime.time(*at))
    late = (now - ring).total_seconds()
    if 0 <= late < LATE_S and last_rang != ring.isoformat(timespec="minutes"):
        return ring
    return None


class Alarm(QObject):
    changed = Signal()
    rang = Signal(str)  # it went off: what it plays
    missed = Signal(str)  # it couldn't go off at this time (ISO): the computer was asleep or off then
    failed = Signal()  # it went off, but nothing started playing

    def __init__(self, player, userlib, parent=None, clock=None):
        super().__init__(parent)
        self._player = player
        self._userlib = userlib
        self._clock = clock or datetime.datetime.now
        self._settings = QSettings("hallucinate", "hallucinate")
        self._on = self._settings.value("alarm/on", False, bool)
        self._time = str(self._settings.value("alarm/time", DEFAULT_TIME) or DEFAULT_TIME)
        if parse_time(self._time) is None:
            self._time = DEFAULT_TIME
        # (kept as "0,1,2": a list of one, or of none, doesn't come back from every settings format as a list)
        self._days = clean_days(str(self._settings.value("alarm/days", ",".join(map(str, WEEKDAYS))) or ""))
        try:
            self._playlist = int(self._settings.value("alarm/playlist", -1))
        except (TypeError, ValueError):
            self._playlist = -1
        self._playlist_name = str(self._settings.value("alarm/playlistName", "") or "")
        self._shuffle = self._settings.value("alarm/shuffle", True, bool)
        try:
            self._fade = min(max(int(self._settings.value("alarm/fade", DEFAULT_FADE)), 0), 600)
        except (TypeError, ValueError):
            self._fade = DEFAULT_FADE
        self._last_rang = str(self._settings.value("alarm/lastRang", "") or "")
        self._next_shown = ""  # what `next` last said, so a ring missed while asleep moves it on too
        self._fade_from = 0.0  # (monotonic) when the fade-in started; 0 while none is running
        self._rang_at = 0.0
        self._started = False
        self._timer = QTimer(self)
        self._timer.setInterval(15000)
        self._timer.timeout.connect(self.check)
        self._ramp = QTimer(self)
        self._ramp.setInterval(250)
        self._ramp.timeout.connect(self._ramp_tick)
        player.stateChanged.connect(self._on_state)
        self._arm()

    def _arm(self):
        if self._on:
            self._timer.start()
            self.check()
        else:
            self._timer.stop()

    def _save(self, key, value):
        self._settings.setValue("alarm/" + key, value)
        self.changed.emit()

    # --- settings ----------------------------------------------------------------------
    @Property(bool, notify=changed)
    def on(self):
        return self._on

    @Slot(bool)
    def setOn(self, on):
        self._on = bool(on)
        self._save("on", self._on)
        self._arm()

    @Property(str, notify=changed)
    def time(self):
        return self._time

    @Slot(str, result=bool)
    def setTime(self, text):
        """"HH:MM" (or "H:MM"); False, and nothing changed, for anything else."""
        at = parse_time(text)
        if at is None:
            return False
        self._time = "%02d:%02d" % at
        self._save("time", self._time)
        return True

    @Property("QVariantList", notify=changed)
    def days(self):
        return list(self._days)

    @Slot(int, bool)
    def setDay(self, day, on):
        days = set(self._days)
        (days.add if on else days.discard)(int(day))
        self._days = clean_days(sorted(days))
        self._save("days", ",".join(map(str, self._days)))

    @Property(int, notify=changed)
    def playlist(self):
        """The playlist it plays: its id, or -1 for Liked Songs."""
        return self._playlist

    @Property(str, notify=changed)
    def playlistName(self):
        return self._playlist_name

    @Slot(int, str)
    def setPlaylist(self, pid, name):
        self._playlist, self._playlist_name = int(pid), str(name or "")
        self._settings.setValue("alarm/playlist", self._playlist)
        self._save("playlistName", self._playlist_name)

    @Property(bool, notify=changed)
    def shuffle(self):
        return self._shuffle

    @Slot(bool)
    def setShuffle(self, on):
        self._shuffle = bool(on)
        self._save("shuffle", self._shuffle)

    @Property(int, notify=changed)
    def fade(self):
        """Seconds it takes to fade in from silence to your volume (0: straight in)."""
        return self._fade

    @Slot(int)
    def setFade(self, seconds):
        self._fade = min(max(int(seconds), 0), 600)
        self._save("fade", self._fade)

    @Property(str, notify=changed)
    def next(self):
        """When it next goes off, as an ISO date and time ("" when it won't)."""
        if not self._on:
            return ""
        ring = next_ring(self._clock(), self._time, self._days)
        self._next_shown = ring.isoformat(timespec="minutes") if ring else ""
        return self._next_shown

    # --- ringing -----------------------------------------------------------------------
    @Slot()
    def check(self):
        if not self._on:
            return
        shown = self._next_shown
        if self.next != shown:  # (its time went by unrung: say the one after)
            self.changed.emit()
            if self._went_by(shown):
                self._last_rang = shown  # (said once)
                self._settings.setValue("alarm/lastRang", self._last_rang)
                self.missed.emit(shown)
        ring = due(self._clock(), self._time, self._days, self._last_rang)
        if ring is None:
            return
        self._last_rang = ring.isoformat(timespec="minutes")
        self._settings.setValue("alarm/lastRang", self._last_rang)
        self.changed.emit()  # (the next one is another day now)
        if self._player.playing:
            logger.info("The alarm went off with music already playing: left as it is")
            return
        self.ring()

    def _went_by(self, when):
        """Whether the ring at `when` (ISO, as `next` gave it) is too long ago to ring now, and never rang."""
        try:
            at = datetime.datetime.fromisoformat(when)
        except (TypeError, ValueError):
            return False
        return (self._clock() - at).total_seconds() >= LATE_S and when != self._last_rang

    @Slot()
    def ring(self):
        """Go off now (also Settings' "Try it")."""
        self._started = False
        self._rang_at = time.monotonic()
        if self._fade > 0:
            self._player.set_wake_gain(0.0)
            self._fade_from = 0.0
            self._ramp.start()
        self._userlib.playPlaylistById(self._playlist, self._shuffle)
        if self._fade <= 0:
            QTimer.singleShot(START_GRACE_S * 1000, self._check_started)
        self.rang.emit(self._playlist_name)

    def _check_started(self):
        if not self._started and not self._player.playing:
            self._stop_fade()
            self.failed.emit()

    @Slot()
    def _on_state(self):
        if not self._rang_at:
            return
        if self._player.playing:
            if not self._started:
                self._started = True
                self._fade_from = time.monotonic()
        elif self._started and self._ramp.isActive():
            self._stop_fade()  # paused or stopped while fading in: it's been heard

    def _ramp_tick(self):
        if not self._started:
            if time.monotonic() - self._rang_at > START_GRACE_S:
                self._check_started()
            return
        done = (time.monotonic() - self._fade_from) / max(self._fade, 1)
        if done >= 1:
            self._stop_fade()
        else:
            self._player.set_wake_gain(done * done)  # (slow at first: the quiet start is what wakes gently)

    def _stop_fade(self):
        self._ramp.stop()
        self._rang_at = 0.0
        self._player.set_wake_gain(1.0)

    def shutdown(self):
        self._timer.stop()
        if self._ramp.isActive():
            self._stop_fade()
