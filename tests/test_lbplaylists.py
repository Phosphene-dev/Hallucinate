"""ListenBrainz's weekly playlists on Discover: the newest of each kind fetched, matched to the library (the songs
you have play from here, the rest listed), kept between runs, and only when switched on and connected."""
import json

from conftest import wait_for
from PySide6.QtCore import QObject, Signal

from hallucinate import lbplaylists
from hallucinate.lbplaylists import ListenBrainzPlaylists, fetch, match

JAMS_OLD = "11111111-1111-4111-8111-111111111111"
JAMS = "22222222-2222-4222-8222-222222222222"
EXPLORE = "33333333-3333-4333-8333-333333333333"
OTHER = "44444444-4444-4444-8444-444444444444"


def _listing():
    def entry(pid, title, date, patch=None):
        ext = {"created_for": "a user"}
        if patch:
            ext["additional_metadata"] = {"algorithm_metadata": {"source_patch": patch}}
        return {"playlist": {"identifier": f"https://listenbrainz.org/playlist/{pid}", "title": title, "date": date,
                             "extension": {"https://musicbrainz.org/doc/jspf#playlist": ext}, "track": []}}

    return {"playlists": [
        entry(JAMS_OLD, "Weekly Jams for a user, week of 2026-11-30 Mon", "2026-11-30T00:00:00+00:00", "weekly-jams"),
        entry(JAMS, "Weekly Jams for a user, week of 2026-12-07 Mon", "2026-12-07T00:00:00+00:00", "weekly-jams"),
        entry(EXPLORE, "Weekly Exploration for a user, week of 2026-12-07 Mon", "2026-12-07T01:00:00+00:00"),  # by title
        entry(OTHER, "Top Discoveries of 2026 for a user", "2026-12-01T00:00:00+00:00", "top-discoveries-for-year"),
        {"playlist": {"title": "Weekly Jams with no id"}},
    ]}


TRACKS = {
    JAMS: [{"title": "Echoes of Dawn", "creator": "Aurora Vale", "album": "Northern Lights",
            "identifier": ["https://musicbrainz.org/recording/x"]},
           {"title": "Nowhere Here", "creator": "Someone Else", "album": "Far Away"},
           {"title": "Café Noir", "creator": "Blue Harbor"},
           {"title": "", "creator": "No Title"}],
    EXPLORE: [{"title": "New One", "creator": "New Artist"}],
}


def fake_request(calls):
    def request(base, path, token=None, payload=None, params=None):
        calls.append((path, token, params))
        if path.endswith("/playlists/createdfor"):
            return _listing()
        pid = path.rsplit("/", 1)[-1]
        return {"playlist": {"identifier": f"https://listenbrainz.org/playlist/{pid}", "track": TRACKS.get(pid, [])}}

    return request


def test_the_newest_of_each_kind_is_fetched():
    calls = []
    found = fetch("https://api.listenbrainz.org", "a user", "tok", request=fake_request(calls))
    assert [(p["kind"], p["id"]) for p in found] == [("weekly-jams", JAMS), ("weekly-exploration", EXPLORE)]
    assert calls[0] == ("/1/user/a%20user/playlists/createdfor", "tok", {"count": 25})
    assert [c[0] for c in calls[1:]] == [f"/1/playlist/{JAMS}", f"/1/playlist/{EXPLORE}"]  # (only those two asked)
    jams = found[0]
    assert jams["title"] == "Weekly Jams" and jams["date"] == "2026-12-07"
    assert jams["url"] == f"https://listenbrainz.org/playlist/{JAMS}/"
    assert [t["title"] for t in jams["tracks"]] == ["Echoes of Dawn", "Nowhere Here", "Café Noir"]  # (no title: left out)


def test_songs_are_matched_to_the_library(db, scan, music):
    scan(music)
    found = fetch("b", "u", request=fake_request([]))
    got = match(db, found)
    assert [s["title"] for s in got[0]["songs"]] == ["Echoes of Dawn", "Café Noir"]
    assert got[0]["missing"] == [{"artist": "Someone Else", "title": "Nowhere Here", "album": "Far Away"}]
    assert got[1]["songs"] == [] and got[1]["missing"][0]["artist"] == "New Artist"


class FakeLB(QObject):
    connectionChanged = Signal()

    def __init__(self):
        super().__init__()
        self.connected, self.server, self.username, self.base, self.token = True, "", "a user", "https://lb", "tok"


class FakeShell(QObject):
    featuresChanged = Signal()

    def __init__(self):
        super().__init__()
        self.on = True

    def featureOn(self, name):
        assert name == "discoverLbPlaylists"
        return self.on


class FakePlayer:
    def __init__(self):
        self.played, self.shuffle = None, None

    def setShuffle(self, on):
        self.shuffle = on

    def playList(self, songs, start):
        self.played = ([s["title"] for s in songs], start)


def _component(tmp_path, monkeypatch, calls, lb=None, shell=None, player=None):
    monkeypatch.setattr(lbplaylists, "fetch", lambda base, user, token: (calls.append((base, user, token)),
                                                                         fetch(base, user, token, fake_request([])))[1])
    return ListenBrainzPlaylists(tmp_path / "lib.db", tmp_path, lb or FakeLB(), player, None, shell or FakeShell())


def test_the_shelf_fills_plays_and_is_kept(db, scan, music, tmp_path, monkeypatch, qapp):
    scan(music)
    calls, player = [], FakePlayer()
    lp = _component(tmp_path, monkeypatch, calls, player=player)
    try:
        assert lp.on and lp.mixes == []
        lp.open()
        assert wait_for(lambda: len(lp.mixes) == 2)
        assert calls == [("https://lb", "a user", "tok")] and not lp.busy
        jams, explore = lp.mixes
        assert jams["title"] == "Weekly Jams" and jams["count"] == 2
        assert jams["note"] == "2 of 3 songs in your library" and jams["url"].endswith(f"{JAMS}/")
        assert explore["count"] == 0 and explore["note"] == "0 of 1 song in your library"
        assert [m["artist"] for m in lp.missingSongs(0)] == ["Someone Else"]
        lp.playMix(0, False)
        assert player.played == (["Echoes of Dawn", "Café Noir"], 0) and player.shuffle is False
        lp.playMixFrom(0, 1)
        assert player.played == (["Echoes of Dawn", "Café Noir"], 1)
        kept = json.loads((tmp_path / "listenbrainz-playlists.json").read_text(encoding="utf-8"))
        assert kept["user"] == "a user" and len(kept["playlists"]) == 2
    finally:
        lp.shutdown()
    # the next start shows what's kept, and doesn't ask again for half a day
    calls.clear()
    again = _component(tmp_path, monkeypatch, calls)
    try:
        again.open()
        assert wait_for(lambda: len(again.mixes) == 2)
        assert calls == []
        again.refresh()  # Check now asks all the same
        assert wait_for(lambda: calls and not again.busy)
        again.forget()
        assert again.mixes == [] and not (tmp_path / "listenbrainz-playlists.json").exists()
    finally:
        again.shutdown()


def test_nothing_is_asked_off_offline_or_away_from_listenbrainz_org(tmp_path, monkeypatch, qapp):
    from hallucinate.core import net

    calls, lb, shell = [], FakeLB(), FakeShell()
    lp = _component(tmp_path, monkeypatch, calls, lb=lb, shell=shell)
    try:
        shell.on = False
        lp.open()
        assert not lp.on and calls == []
        shell.on = True
        lb.server = "https://maloja.example/apis/listenbrainz"  # a server of your own makes none
        lb.connectionChanged.emit()
        assert not lp.on and calls == []
        lb.server = ""
        net.set_offline(True)
        try:
            lp.refresh()
        finally:
            net.set_offline(False)
        assert lp.on and calls == [] and not lp.busy
        lb.connected = False
        shell.featuresChanged.emit()
        assert not lp.on and lp.mixes == []
    finally:
        lp.shutdown()


def test_a_failed_fetch_is_said_on_the_shelf(tmp_path, monkeypatch, qapp):
    def down(base, user, token):
        raise RuntimeError("Couldn't reach ListenBrainz: timed out")

    monkeypatch.setattr(lbplaylists, "fetch", down)
    lp = ListenBrainzPlaylists(tmp_path / "lib.db", tmp_path, FakeLB(), None, None, FakeShell())
    try:
        lp.open()
        assert wait_for(lambda: not lp.busy and lp.status)
        assert "timed out" in lp.status and lp.mixes == []
    finally:
        lp.shutdown()
