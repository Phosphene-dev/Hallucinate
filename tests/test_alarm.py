import datetime

import pytest
from conftest import wait_for
from PySide6.QtCore import QObject, QSettings, Signal

from hallucinate import alarm as alarm_mod
from hallucinate.alarm import Alarm, clean_days, due, next_ring, parse_time

MON = datetime.datetime(2026, 12, 7, 6, 0)  # a Monday


def test_times_and_days_are_read_carefully():
    assert parse_time("7:05") == (7, 5) and parse_time("23:59") == (23, 59)
    assert parse_time("24:00") is None and parse_time("7") is None and parse_time("a:b") is None and parse_time(None) is None
    assert clean_days("4,0,0,9,x") == [0, 4] and clean_days(["6", 2]) == [2, 6] and clean_days("") == [] and clean_days(3) == [3]


def test_the_next_ring_is_on_one_of_its_days():
    assert next_ring(MON, "07:00", [0, 1, 2, 3, 4]) == datetime.datetime(2026, 12, 7, 7, 0)
    assert next_ring(MON.replace(hour=8), "07:00", [0, 1, 2, 3, 4]) == datetime.datetime(2026, 12, 8, 7, 0)
    assert next_ring(MON.replace(hour=8), "07:00", [5]) == datetime.datetime(2026, 12, 12, 7, 0)  # Saturday
    assert next_ring(MON.replace(hour=8), "07:00", [0]) == datetime.datetime(2026, 12, 14, 7, 0)  # next Monday
    assert next_ring(MON, "07:00", []) is None and next_ring(MON, "nope", [0]) is None


def test_it_is_due_only_just_after_its_time_and_once():
    at = MON.replace(hour=7)
    assert due(at, "07:00", [0], "") == at
    assert due(at + datetime.timedelta(minutes=4), "07:00", [0], "") == at
    assert due(at + datetime.timedelta(minutes=6), "07:00", [0], "") is None  # asleep at the time: stays quiet
    assert due(at - datetime.timedelta(minutes=1), "07:00", [0], "") is None
    assert due(at, "07:00", [1], "") is None  # not a Monday alarm
    assert due(at, "07:00", [0], "2026-12-07T07:00") is None  # already rang


class FakePlayer(QObject):
    stateChanged = Signal()

    def __init__(self):
        super().__init__()
        self.playing = False
        self.gains = []

    def set_wake_gain(self, gain):
        self.gains.append(gain)


class FakeUserLib(QObject):
    def __init__(self, player, starts=True):
        super().__init__()
        self.player, self.starts, self.played = player, starts, []

    def playPlaylistById(self, pid, shuffle=False):
        self.played.append((pid, shuffle))
        if self.starts:
            self.player.playing = True
            self.player.stateChanged.emit()


@pytest.fixture
def clean_alarm_settings():
    s = QSettings("hallucinate", "hallucinate")
    s.remove("alarm")
    yield
    s.remove("alarm")


def test_the_alarm_rings_its_playlist_once_and_fades_in(qapp, clean_alarm_settings, monkeypatch):
    now = [MON.replace(hour=6, minute=59)]
    player = FakePlayer()
    lib = FakeUserLib(player)
    a = Alarm(player, lib, clock=lambda: now[0])
    rang = []
    a.rang.connect(rang.append)
    try:
        assert not a.on and a.next == "" and a.days == [0, 1, 2, 3, 4] and a.time == "07:00" and a.playlist == -1
        a.setOn(True)
        a.setPlaylist(4, "Mornings")
        a.setShuffle(False)
        a.setFade(1)
        assert a.next == "2026-12-07T07:00"
        a.check()
        assert not lib.played
        now[0] = MON.replace(hour=7, minute=1)
        a.check()
        assert lib.played == [(4, False)] and rang == ["Mornings"] and player.gains[0] == 0.0
        assert wait_for(lambda: player.gains[-1] == 1.0, timeout=4)  # faded in, all the way
        assert 0 < max(g for g in player.gains[1:-1] or [0.5]) < 1
        a.check()
        assert len(lib.played) == 1  # once
        assert a.next == "2026-12-08T07:00"
        assert not a.setTime("25:00") and a.time == "07:00"
        assert a.setTime("6:30") and a.time == "06:30"
        a.setDay(1, False)
        assert a.days == [0, 2, 3, 4]
        again = Alarm(player, lib, clock=lambda: now[0])  # all kept
        assert (again.on, again.time, again.days, again.playlist, again.playlistName, again.shuffle, again.fade) == (
            True, "06:30", [0, 2, 3, 4], 4, "Mornings", False, 1)
        again.shutdown()
    finally:
        a.shutdown()


def test_music_already_playing_is_left_alone(qapp, clean_alarm_settings):
    player = FakePlayer()
    player.playing = True
    lib = FakeUserLib(player)
    a = Alarm(player, lib, clock=lambda: MON.replace(hour=7))
    try:
        a.setOn(True)
        a.check()
        assert not lib.played and not player.gains
    finally:
        a.shutdown()


def test_an_alarm_with_nothing_to_play_says_so(qapp, clean_alarm_settings, monkeypatch):
    monkeypatch.setattr(alarm_mod, "START_GRACE_S", 0.3)
    player = FakePlayer()
    lib = FakeUserLib(player, starts=False)
    a = Alarm(player, lib, clock=lambda: MON)
    failed = []
    a.failed.connect(lambda: failed.append(True))
    try:
        a.ring()  # ("Try it now")
        assert wait_for(lambda: failed, timeout=3)
        assert player.gains[-1] == 1.0  # the volume isn't left at silence
    finally:
        a.shutdown()


def test_a_missed_alarm_moves_next_on_and_odd_settings_are_survived(qapp, clean_alarm_settings):
    now = [MON.replace(hour=6)]
    QSettings("hallucinate", "hallucinate").setValue("alarm/playlist", "not a number")
    player = FakePlayer()
    a = Alarm(player, FakeUserLib(player), clock=lambda: now[0])
    changed, missed = [], []
    a.changed.connect(lambda: changed.append(True))
    a.missed.connect(missed.append)
    try:
        assert a.playlist == -1
        a.setOn(True)
        assert a.next == "2026-12-07T07:00"
        changed.clear()
        now[0] = MON.replace(hour=9)  # slept through it
        a.check()
        assert changed and a.next == "2026-12-08T07:00"
        assert missed == ["2026-12-07T07:00"]  # and it says so, once
        a.check()
        assert missed == ["2026-12-07T07:00"]
        now[0] = MON.replace(day=8, hour=7, minute=2)  # the next one, a little late (just woken up): it rings
        a.check()
        assert missed == ["2026-12-07T07:00"] and player.playing
    finally:
        a.shutdown()
