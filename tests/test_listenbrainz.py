import json
import uuid

import pytest
from conftest import wait_for
from PySide6.QtCore import QObject, Signal

from hallucinate import listenbrainz
from hallucinate.listenbrainz import (
    ListenBrainzScrobbler,
    fetch_listenbrainz_history,
    lb_request,
    parse_lastfm_page,
    parse_listens,
    track_metadata,
)
from hallucinate.userlib import UserLibrary


class FakePlayer(QObject):
    trackChanged = Signal()
    stateChanged = Signal()
    played = Signal(object)
    skipped = Signal(object)
    seeked = Signal(int)

    def __init__(self):
        super().__init__()
        self.current = {}
        self.playing = False
        self.position = 0
        self.duration = 0


def uid(name):
    """A MusicBrainz-style id (a UUID) made from a name."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, name))


def test_track_metadata_and_listen_parsers():
    metadata = track_metadata({"artist": "Björk", "title": "Jóga", "album": "Homogenic",
                               "duration": 251, "track_no": 2})
    assert metadata["artist_name"] == "Björk"
    assert metadata["track_name"] == "Jóga"
    assert metadata["release_name"] == "Homogenic"
    assert metadata["additional_info"]["duration"] == 251
    assert metadata["additional_info"]["tracknumber"] == 2

    listens = parse_listens({"payload": {"listens": [{
        "listened_at": 123,
        "track_metadata": {"artist_name": "Björk", "track_name": "Jóga", "release_name": "Homogenic"},
    }]}})
    assert listens == [{"ts": 123, "artist": "Björk", "title": "Jóga", "album": "Homogenic"}]
    legacy, pages = parse_lastfm_page({"recenttracks": {
        "track": [{"name": "Jóga", "artist": {"#text": "Björk"}, "album": {"#text": "Homogenic"},
                   "date": {"uts": "123"}}, {"name": "Live now", "artist": {"#text": "Björk"}}],
        "@attr": {"totalPages": "2"},
    }})
    assert pages == 2
    assert legacy == [{"ts": 123, "artist": "Björk", "title": "Jóga", "album": "Homogenic"}]


def test_token_validation_uses_authorization_header(monkeypatch):
    requests = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return b'{"valid":true,"user_name":"listener"}'

    def open_url(request, timeout):
        requests.append(request)
        assert timeout == 20
        return Response()

    monkeypatch.setattr(listenbrainz.net, "urlopen", open_url)

    result = lb_request("https://api.listenbrainz.org", "/1/validate-token", "secret-token")

    assert result["valid"]
    assert requests[0].get_header("Authorization") == "Token secret-token"


def test_fetch_listenbrainz_history_paginates_and_quotes_username(monkeypatch):
    responses = [
        [{"ts": 100, "artist": "Artist", "title": "New", "album": "A"},
         {"ts": 90, "artist": "Artist", "title": "Old", "album": "A"}],
        [{"ts": 80, "artist": "Artist", "title": "Older", "album": "A"}],
        [],
    ]
    calls = []

    def request(base, path, token, params):
        calls.append((path, token, dict(params)))
        return {"payload": {"listens": [
            {"listened_at": item["ts"], "track_metadata": {
                "artist_name": item["artist"], "track_name": item["title"], "release_name": item["album"],
            }} for item in responses.pop(0)
        ]}}

    progress = []
    monkeypatch.setattr(listenbrainz, "lb_request", request)
    result = fetch_listenbrainz_history("https://lb.example", "person/name", "token", progress.append)

    assert [item["ts"] for item in result] == [100, 90, 80]
    assert calls[0] == ("/1/user/person%2Fname/listens", "token", {"count": 1000})
    assert calls[1][2] == {"count": 1000, "max_ts": 90}
    assert progress == [2, 3]


def test_imported_history_deduplicates_and_updates_matched_play_counts(db, scan, music):
    scan(music)
    track = next(item for item in db._rows("SELECT * FROM tracks") if item["title"] == "Echoes of Dawn")
    listens = [
        {"ts": 1700000000, "artist": "Aurora Vale", "title": "Echoes of Dawn", "album": "Northern Lights"},
        {"ts": 1700000000, "artist": "Aurora Vale", "title": "Echoes of Dawn", "album": "Northern Lights"},
        {"ts": 1700000100, "artist": "Unknown", "title": "Elsewhere", "album": "Elsewhere"},
    ]
    result = db.import_plays(listens, "listenbrainz")

    assert result == {"added": 2, "matched": 1}
    assert db.most_played(5)[0]["path"] == track["path"]
    assert db.most_played(5)[0]["plays"] == 1
    assert db.import_plays(listens, "listenbrainz") == {"added": 0, "matched": 0}


def test_history_import_runs_off_thread_into_user_library(db, scan, music, tmp_path, monkeypatch, qapp):
    scan(music)
    db_path = db.conn.execute("PRAGMA database_list").fetchone()["file"]
    player = FakePlayer()
    userlib = UserLibrary(db_path, player)
    scrobbler = ListenBrainzScrobbler(player, tmp_path, userlib)
    monkeypatch.setattr(listenbrainz, "fetch_listenbrainz_history", lambda *args: [
        {"ts": 1700000000, "artist": "Aurora Vale", "title": "Echoes of Dawn", "album": "Northern Lights"},
    ])

    scrobbler.importHistory("listenbrainz", "listener")
    assert wait_for(lambda: not scrobbler.importing)
    assert "Imported 1 new listen (1 matched" in scrobbler.importStatus
    assert db.most_played(5)[0]["plays"] == 1

    scrobbler.shutdown()
    userlib.shutdown()


def test_listenbrainz_keyring_connection_and_offline_queue(tmp_path, monkeypatch, qapp):
    secrets = {}
    monkeypatch.setattr(listenbrainz.keyring, "get_password", lambda service, user: secrets.get((service, user)))
    monkeypatch.setattr(listenbrainz.keyring, "set_password",
                        lambda service, user, value: secrets.__setitem__((service, user), value))
    monkeypatch.setattr(listenbrainz.keyring, "delete_password",
                        lambda service, user: secrets.pop((service, user), None))
    requests = []

    def request(base, path, token=None, payload=None, params=None):
        requests.append((path, token, payload))
        if path == "/1/validate-token":
            return {"valid": True, "user_name": "listener"}
        return {"status": "ok"}

    monkeypatch.setattr(listenbrainz, "lb_request", request)
    player = FakePlayer()
    scrobbler = ListenBrainzScrobbler(player, tmp_path)
    track = {"path": "/music/song.flac", "artist": "Artist", "title": "Song", "album": "Record", "duration": 180}
    scrobbler._queue_listen(track, 1700000000)
    assert scrobbler.pendingCount == 1
    assert json.loads((tmp_path / "listenbrainz-listens.json").read_text(encoding="utf-8"))[0]["track_metadata"]["track_name"] == "Song"

    scrobbler.connectToken("secure-token", "")
    assert wait_for(lambda: scrobbler.connected and not scrobbler.busy)
    assert secrets[(listenbrainz.KEYRING_SERVICE, "token")] == "secure-token"
    assert secrets[(listenbrainz.KEYRING_SERVICE, "user")] == "listener"
    assert requests[0][0:2] == ("/1/validate-token", "secure-token")
    assert wait_for(lambda: scrobbler.pendingCount == 0)
    assert any(call[2] and call[2]["listen_type"] == "single" for call in requests)

    player.current = track
    player.playing = True
    player.stateChanged.emit()
    assert wait_for(lambda: any(call[2] and call[2]["listen_type"] == "playing_now" for call in requests))
    assert wait_for(lambda: not scrobbler.busy)
    scrobbler.disconnectAccount()
    assert not scrobbler.connected
    assert wait_for(lambda: (listenbrainz.KEYRING_SERVICE, "token") not in secrets)
    scrobbler.shutdown()


def _scrobbler(tmp_path, monkeypatch, request, secrets=None):
    secrets = {} if secrets is None else secrets
    monkeypatch.setattr(listenbrainz.keyring, "get_password", lambda service, user: secrets.get((service, user)))
    monkeypatch.setattr(listenbrainz.keyring, "set_password",
                        lambda service, user, value: secrets.__setitem__((service, user), value))
    monkeypatch.setattr(listenbrainz.keyring, "delete_password",
                        lambda service, user: secrets.pop((service, user), None))
    monkeypatch.setattr(listenbrainz, "lb_request", request)
    player = FakePlayer()
    scrobbler = ListenBrainzScrobbler(player, tmp_path)
    scrobbler._timer.stop()  # the tests tick by hand
    return player, scrobbler


def _listens(n):
    return [{"listened_at": 1000 + i, "track_metadata": {"artist_name": "A", "track_name": f"Song {i}"}}
            for i in range(n)]


def test_listens_count_by_the_last_fm_rule(tmp_path, monkeypatch, qapp):
    import time

    player, scrobbler = _scrobbler(tmp_path, monkeypatch, lambda *a, **k: {"status": "ok"})
    try:
        player.current = {"path": "/long.flac", "artist": "A", "title": "Long", "duration": 600}
        player.duration, player.playing = 600_000, True
        player.trackChanged.emit()

        def tick():
            player.position += 1000
            scrobbler._last_tick = time.monotonic() - 1.0
            scrobbler._last_position = player.position - 1000
            scrobbler._count()

        scrobbler._listened_ms = 60_000  # the old rule (30 s) would have counted it by now
        tick()
        assert scrobbler.pendingCount == 0
        scrobbler._listened_ms = 239_500  # four minutes: it counts
        tick()
        assert scrobbler.pendingCount == 1
        tick()
        assert scrobbler.pendingCount == 1
        player.position = 0
        player.trackChanged.emit()  # repeat one: the same song again
        scrobbler._listened_ms = 239_500
        tick()
        assert scrobbler.pendingCount == 2
    finally:
        scrobbler.shutdown()


def test_queued_listens_go_in_batches(tmp_path, monkeypatch, qapp):
    sent = []

    def request(base, path, token=None, payload=None, params=None):
        sent.append(payload)
        return {"status": "ok"}

    _player, scrobbler = _scrobbler(tmp_path, monkeypatch, request)
    try:
        scrobbler._token = "token"
        scrobbler._pending = _listens(150)
        scrobbler._flush()
        assert wait_for(lambda: scrobbler.pendingCount == 0)
        assert [len(p["payload"]) for p in sent] == [100, 50]
        assert sent[0]["listen_type"] == "import"
    finally:
        scrobbler.shutdown()


def test_a_listen_listenbrainz_refuses_is_dropped(tmp_path, monkeypatch, qapp):
    sent = []

    def request(base, path, token=None, payload=None, params=None):
        sent.append([item["track_metadata"]["track_name"] for item in payload["payload"]])
        if any(name == "Song 1" for name in sent[-1]):
            raise listenbrainz.Rejected(400, "ListenBrainz rejected the request (400)")
        return {"status": "ok"}

    _player, scrobbler = _scrobbler(tmp_path, monkeypatch, request)
    try:
        scrobbler._token = "token"
        scrobbler._pending = _listens(3)
        scrobbler._flush()
        assert wait_for(lambda: scrobbler.pendingCount == 0 and not scrobbler.busy)
        assert sent == [["Song 0", "Song 1", "Song 2"], ["Song 0"], ["Song 1"], ["Song 2"]]
        assert scrobbler.rejectedCount == 1 and scrobbler.rejected[0]["track"] == "Song 1"
    finally:
        scrobbler.shutdown()


def test_a_revoked_token_signs_out_instead_of_retrying(tmp_path, monkeypatch, qapp):
    secrets = {(listenbrainz.KEYRING_SERVICE, "token"): "old", (listenbrainz.KEYRING_SERVICE, "user"): "me"}

    def request(*_a, **_k):
        raise listenbrainz.Rejected(401, "ListenBrainz rejected the request (401)")

    _player, scrobbler = _scrobbler(tmp_path, monkeypatch, request, secrets)
    try:
        assert scrobbler.connected
        scrobbler._pending = _listens(2)
        scrobbler._flush()
        assert wait_for(lambda: not scrobbler.connected)
        assert "connect ListenBrainz again" in scrobbler.status and "401" in scrobbler.lastError
        assert scrobbler.pendingCount == 2
        assert wait_for(lambda: (listenbrainz.KEYRING_SERVICE, "token") not in secrets)
    finally:
        scrobbler.shutdown()


def test_a_server_of_your_own_is_normalised_and_remembered(monkeypatch, qapp, tmp_path):
    """Maloja, Koito and Multi-Scrobbler speak the ListenBrainz API under a path of their own; the server is kept, so
    listens (and the token) never go to listenbrainz.org after a restart."""
    import pytest

    from hallucinate import listenbrainz as lb

    assert lb.normalize_server("") == ""
    assert lb.normalize_server("https://api.listenbrainz.org/") == ""
    assert lb.normalize_server("maloja.home.lan/apis/listenbrainz/") == "https://maloja.home.lan/apis/listenbrainz"
    assert lb.normalize_server("http://192.168.1.5:42010/apis/listenbrainz/1/submit-listens") == \
        "http://192.168.1.5:42010/apis/listenbrainz"
    with pytest.raises(ValueError):
        lb.normalize_server("ftp://example.com")
    assert lb.server_label("") == "ListenBrainz" and lb.server_label("https://koito.example/apis/listenbrainz") == "koito.example"

    store = {}
    monkeypatch.setattr(lb.keyring, "get_password", lambda s, k: store.get(k))
    monkeypatch.setattr(lb.keyring, "set_password", lambda s, k, v: store.__setitem__(k, v))
    calls = []

    def fake(base, path, token=None, payload=None, params=None):
        calls.append((base, path))
        return {"valid": True, "user_name": "me"}
    monkeypatch.setattr(lb, "lb_request", fake)

    from conftest import wait_for
    from PySide6.QtCore import QObject, Signal

    class P(QObject):
        trackChanged = Signal()
        stateChanged = Signal()
        seeked = Signal(int)
        current, playing, position, duration = {}, False, 0, 0

    player = P()
    s = lb.ListenBrainzScrobbler(player, tmp_path)
    try:
        s.connectToken("tok", "maloja.example.com/apis/listenbrainz")
        assert wait_for(lambda: s.connected, timeout=4)
        assert calls[0] == ("https://maloja.example.com/apis/listenbrainz", "/1/validate-token")
        assert s.server == "https://maloja.example.com/apis/listenbrainz" and s.serverName == "maloja.example.com"
        assert "maloja.example.com" in s.status
        again = lb.ListenBrainzScrobbler(player, tmp_path)  # after a restart
        assert again._base == "https://maloja.example.com/apis/listenbrainz"
        again.shutdown()
    finally:
        s._qsettings.remove("listenbrainz/server")
        s.shutdown()


def test_loves_are_fetched_page_by_page(monkeypatch):
    calls = []

    def request(base, path, token=None, payload=None, params=None):
        calls.append((path, dict(params or {})))
        items = [{"score": 1, "track_metadata": {"artist_name": "Björk", "track_name": f"Song {params['offset'] + i}"}}
                 for i in range(100 if params["offset"] == 0 else 20)]
        items.append({"score": 1, "track_metadata": {"artist_name": "", "track_name": "no artist"}})  # skipped
        return {"feedback": items, "total_count": 122, "offset": params["offset"]}

    monkeypatch.setattr(listenbrainz, "lb_request", request)
    pairs = listenbrainz.fetch_loves("https://api.listenbrainz.org", "a user/x", "tok")
    assert len(pairs) == 120 and pairs[0] == ("Björk", "Song 0")
    assert calls[0][0] == "/1/feedback/user/a%20user%2Fx/get-feedback"
    assert calls[0][1] == {"score": 1, "metadata": "true", "count": 100, "offset": 0}
    assert [c[1]["offset"] for c in calls] == [0, 101]  # stops once total_count is reached


class FakeUserLib(QObject):
    likeChanged = Signal(object, bool)

    def __init__(self):
        super().__init__()
        self.loved = []

    def likeLoved(self, pairs, source="lastfm"):
        self.loved.append((pairs, source))


def _loves_scrobbler(tmp_path, monkeypatch, request, userlib=None):
    monkeypatch.setattr(listenbrainz.keyring, "get_password", lambda service, user: None)
    monkeypatch.setattr(listenbrainz, "lb_request", request)
    scrobbler = ListenBrainzScrobbler(FakePlayer(), tmp_path, userlib)
    scrobbler._timer.stop()
    scrobbler._token, scrobbler._user = "token", "listener"
    return scrobbler


def test_likes_love_songs_on_listenbrainz_in_order(tmp_path, monkeypatch, qapp):
    sent = []

    def request(base, path, token=None, payload=None, params=None):
        if path == "/1/metadata/lookup/":
            title = params["recording_name"]
            return {} if title == "Unknown" else {"recording_mbid": uid(title), "recording_name": title}
        sent.append((path, token, payload))
        return {"status": "ok"}

    lib = FakeUserLib()
    scrobbler = _loves_scrobbler(tmp_path, monkeypatch, request, lib)
    try:
        assert scrobbler.lovesAvailable and scrobbler.syncLoves  # on by default with listenbrainz.org
        lib.likeChanged.emit([("A", "One"), ("A", "Unknown"), ("", "no artist")], True)
        lib.likeChanged.emit([("A", "One")], False)
        assert wait_for(lambda: len(sent) == 2 and not scrobbler._love_sending)
        assert sent == [("/1/feedback/recording-feedback", "token", {"recording_mbid": uid("One"), "score": 1}),
                        ("/1/feedback/recording-feedback", "token", {"recording_mbid": uid("One"), "score": 0})]
        scrobbler.setSyncLoves(False)
        lib.likeChanged.emit([("A", "Two")], True)
        assert not scrobbler._love_sending and len(sent) == 2
        scrobbler.setSyncLoves(True)
        scrobbler._server = "https://maloja.example/apis/listenbrainz"  # a server of your own: no loves sent
        assert not scrobbler.lovesAvailable
        lib.likeChanged.emit([("A", "Two")], True)
        assert not scrobbler._love_sending and len(sent) == 2
    finally:
        scrobbler.shutdown()


def test_a_turned_down_love_stops_the_rest(tmp_path, monkeypatch, qapp):
    asked = []

    def request(base, path, token=None, payload=None, params=None):
        asked.append(path)
        if path == "/1/metadata/lookup/":
            return {"recording_mbid": uid("m")}
        raise listenbrainz.Rejected(401, "no")

    scrobbler = _loves_scrobbler(tmp_path, monkeypatch, request)
    try:
        scrobbler.love([("A", f"Song {i}") for i in range(5)], True)
        assert wait_for(lambda: not scrobbler._love_sending)
        assert asked == ["/1/metadata/lookup/", "/1/feedback/recording-feedback"] and not scrobbler._love_queue
    finally:
        scrobbler.shutdown()


def test_listenbrainz_loves_are_liked_here(tmp_path, monkeypatch, qapp):
    def request(base, path, token=None, payload=None, params=None):
        assert path == "/1/feedback/user/listener/get-feedback" and token == "token"
        return {"feedback": [{"track_metadata": {"artist_name": "Band", "track_name": "Song A"}}], "total_count": 1}

    lib = FakeUserLib()
    scrobbler = _loves_scrobbler(tmp_path, monkeypatch, request, lib)
    try:
        scrobbler.importLoves()
        assert scrobbler.lovesBusy
        assert wait_for(lambda: lib.loved == [([("Band", "Song A")], "listenbrainz")])
        assert not scrobbler.lovesBusy
    finally:
        scrobbler.shutdown()


def test_a_failed_loves_fetch_is_said(tmp_path, monkeypatch, qapp):
    def request(base, path, token=None, payload=None, params=None):
        raise RuntimeError("Couldn't reach ListenBrainz: timed out")

    lib = FakeUserLib()
    scrobbler = _loves_scrobbler(tmp_path, monkeypatch, request, lib)
    try:
        scrobbler.importLoves()
        assert wait_for(lambda: not scrobbler.lovesBusy)
        assert "timed out" in scrobbler.status and not lib.loved
    finally:
        scrobbler.shutdown()


def test_loves_going_to_listenbrainz_are_said_once(tmp_path, monkeypatch, qapp):
    from PySide6.QtCore import QSettings

    settings = QSettings("hallucinate", "hallucinate")
    settings.remove("listenbrainz/lovesNoticeShown")  # (connecting, in an earlier test, marks it said)
    scrobbler = _loves_scrobbler(tmp_path, monkeypatch, lambda *a, **k: {})
    try:
        assert scrobbler.lovesNotice  # connected before 2.7, and the switch is on
        scrobbler.lovesNoticeShown()
        assert not scrobbler.lovesNotice
        settings.remove("listenbrainz/lovesNoticeShown")
        scrobbler.setSyncLoves(False)
        assert not scrobbler.lovesNotice  # (switched off already: nothing to say)
        scrobbler.setSyncLoves(True)
        scrobbler._token = ""
        assert not scrobbler.lovesNotice  # not connected
    finally:
        scrobbler.shutdown()
        settings.remove("listenbrainz/lovesNoticeShown")
        settings.remove("listenbrainz/syncLoves")


def test_a_playlist_goes_up_as_recordings_in_order():
    looked = []

    def lookup(artist, title):
        looked.append((artist, title))
        return "" if title == "Unknown" else uid(title)

    made = []

    def request(base, path, token=None, payload=None, params=None):
        made.append((path, token, payload))
        return {"playlist_mbid": uid("new")}

    tracks = [{"artist": "A", "title": "One", "album": "First", "path": "/1"}, {"artist": "A", "title": "Unknown", "path": "/2"},
              {"artist": "", "title": "no artist", "path": "/3"}, {"artist": "a", "title": "ONE", "path": "/4"}]
    old = listenbrainz.lb_request
    listenbrainz.lb_request = request
    try:
        result = listenbrainz.create_playlist("https://api.listenbrainz.org", "token", "Mine", tracks, lookup=lookup)
    finally:
        listenbrainz.lb_request = old
    assert result == {"mbid": uid("new"), "sent": 2, "skipped": 2}
    assert looked == [("A", "One"), ("A", "Unknown")]  # each song once, whatever its case
    path, token, payload = made[0]
    assert path == "/1/playlist/create" and token == "token"
    playlist = payload["playlist"]
    assert playlist["title"] == "Mine" and playlist["extension"][listenbrainz.JSPF_PLAYLIST] == {"public": False}
    assert [t["identifier"] for t in playlist["track"]] == [["https://musicbrainz.org/recording/" + uid("One")]] * 2
    assert playlist["track"][0]["album"] == "First" and "album" not in playlist["track"][1]


def test_a_playlist_with_no_known_songs_makes_nothing_and_a_busy_lookup_is_tried_again():
    calls = []

    def flaky(artist, title):
        calls.append(title)
        if len(calls) == 1:
            raise RuntimeError("Couldn't reach ListenBrainz: HTTP Error 429")
        return ""

    pauses = []
    result = listenbrainz.create_playlist("b", "t", "x", [{"artist": "A", "title": "S", "path": "/1"}] * 3, lookup=flaky,
                                          pause=pauses.append)
    assert result == {"mbid": "", "sent": 0, "skipped": 3} and calls == ["S", "S"] and pauses == [5]
    long = [{"artist": "A", "title": f"S{i}", "path": f"/{i}"} for i in range(listenbrainz.MAX_PLAYLIST + 3)]
    with pytest.raises(RuntimeError):  # (a second failure ends it)
        listenbrainz.create_playlist("b", "t", "x", long, lookup=lambda a, t: (_ for _ in ()).throw(RuntimeError("down")),
                                     pause=lambda s: None)


def test_only_musicbrainz_ids_are_taken_from_the_server(monkeypatch):
    monkeypatch.setattr(listenbrainz, "lb_request", lambda *a, **k: {"recording_mbid": "../../evil?x=1"})
    assert listenbrainz.lookup_recording("b", "A", "T") == ""
    monkeypatch.setattr(listenbrainz, "lb_request", lambda *a, **k: {"playlist_mbid": "javascript:alert(1)"})
    with pytest.raises(RuntimeError):  # nothing to link to
        listenbrainz.create_playlist("b", "t", "x", [{"artist": "A", "title": "S", "path": "/1"}], lookup=lambda a, t: uid(t))


class PlaylistUserLib(FakeUserLib):
    def __init__(self, tracks):
        super().__init__()
        self.tracks = tracks

    def export_tracks(self, kind):
        return self.tracks if kind == "playlist" else []


def test_sending_a_playlist_says_where_it_went(tmp_path, monkeypatch, qapp):
    def request(base, path, token=None, payload=None, params=None):
        if path == "/1/metadata/lookup/":
            return {"recording_mbid": uid(params["recording_name"])} if params["recording_name"] != "Gone" else {}
        assert path == "/1/playlist/create"
        return {"playlist_mbid": uid("abc").upper()}

    lib = PlaylistUserLib([{"artist": "A", "title": "One", "path": "/1"}, {"artist": "A", "title": "Gone", "path": "/2"}])
    scrobbler = _loves_scrobbler(tmp_path, monkeypatch, request, lib)
    said = []
    scrobbler.playlistSent.connect(lambda *a: said.append(a))
    try:
        scrobbler.sendPlaylist("playlist", "Road trip")
        assert scrobbler.playlistSending
        assert wait_for(lambda: said)
        assert said == [("https://listenbrainz.org/playlist/" + uid("abc") + "/", 1, 1, "")] and not scrobbler.playlistSending
        scrobbler.sendPlaylist("liked", "Liked Songs")  # (nothing in it here)
        assert said[-1][3] and not scrobbler.playlistSending
        scrobbler._server = "https://maloja.example/apis/listenbrainz"  # a server of your own: not sent
        scrobbler.sendPlaylist("playlist", "Road trip")
        assert len(said) == 2 and not scrobbler.playlistSending
    finally:
        scrobbler.shutdown()


def test_sending_a_playlist_offline_or_failing_is_said(tmp_path, monkeypatch, qapp):
    from hallucinate.core import net

    def request(base, path, token=None, payload=None, params=None):
        raise listenbrainz.Rejected(401, "ListenBrainz rejected the request (401)")

    lib = PlaylistUserLib([{"artist": "A", "title": "One", "path": "/1"}])
    scrobbler = _loves_scrobbler(tmp_path, monkeypatch, request, lib)
    said = []
    scrobbler.playlistSent.connect(lambda *a: said.append(a))
    try:
        monkeypatch.setattr(net, "is_offline", lambda: True)
        scrobbler.sendPlaylist("playlist", "x")
        assert said and "Offline" in said[0][3] and not scrobbler.playlistSending
        monkeypatch.setattr(net, "is_offline", lambda: False)
        scrobbler.sendPlaylist("playlist", "x")
        assert wait_for(lambda: len(said) == 2)
        assert said[1][0] == "" and "401" in said[1][3]
    finally:
        scrobbler.shutdown()
