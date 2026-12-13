"""Every page and overlay, in every theme: no QML warnings, and in dark themes no glaring unthemed white blocks.

This catches bugs like the Stats rows that fell back to white when their colour binding failed. Rendering uses
Qt's software renderer, so shader effects are left out, but every control, colour and layout is drawn."""
import json
import os

import numpy as np
import pytest
from conftest import release_qml
from PySide6.QtCore import Q_ARG, Q_RETURN_ARG, QCoreApplication, QEvent, QMetaObject, QObject, QPointF, Qt, QUrl
from PySide6.QtGui import QIcon, QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from hallucinate.app import QML_STYLE
from hallucinate.core.db import Database

PAGES = ("home", "discover", "albums", "artists", "songs", "folders", "liked", "stats", "history", "recap", "health",
         "visualizer", "settings")
BLOCK = 24


def white_blocks(image, threshold=0.92, share=0.95):
    """(x, y) of BLOCK-pixel squares that are nearly all near-white."""
    img = image.convertToFormat(QImage.Format.Format_RGB32)
    w, h = img.width(), img.height()
    arr = np.frombuffer(img.constBits(), np.uint8, img.bytesPerLine() * h).reshape(h, img.bytesPerLine())
    px = arr[:, : w * 4].reshape(h, w, 4)[:, :, :3].astype(np.float32) / 255  # BGRA in memory
    lum = 0.0722 * px[:, :, 0] + 0.7152 * px[:, :, 1] + 0.2126 * px[:, :, 2]
    bright = lum > threshold
    hb, wb = h // BLOCK, w // BLOCK
    blocks = bright[: hb * BLOCK, : wb * BLOCK].reshape(hb, BLOCK, wb, BLOCK).mean(axis=(1, 3))
    ys, xs = np.nonzero(blocks >= share)
    return [(int(x) * BLOCK, int(y) * BLOCK) for y, x in zip(ys, xs)]


def plain(value):
    """A QML `var` property as Python data: older PySide6 hands back a QJSValue."""
    return value.toVariant() if hasattr(value, "toVariant") else value


def seed(tmp_path):
    """A small library: two albums with plays, a like, a rating, a playlist and a smart playlist."""
    music = tmp_path / "Music"
    db = Database(tmp_path / "library.db")
    for n, (artist, album) in enumerate((("Aurora Vale", "Northern Lights"), ("Blue Harbor", "Tidal"))):
        for i in range(4):
            path = str(music / artist / album / f"{i + 1:02d}.flac")
            db.upsert_track({
                "path": path, "mtime": 0, "size": 1, "title": f"Song {n}{i}", "artist": artist, "album_artist": artist,
                "aa_tag": 1, "album": album, "album_key": f"k{n}", "track_no": i + 1, "disc_no": 0, "year": 2000 + n,
                "genre": "Dream Pop", "duration": 180.0 + i, "fmt": "FLAC", "codec": "FLAC", "bitrate": 900_000,
                "sample_rate": 96000 if (n, i) == (0, 0) else 44100,
                # one hi-res, explicit song (its badges are drawn and can be switched off)
                "bit_depth": 24 if (n, i) == (0, 0) else 16, "explicit": 1 if (n, i) == (0, 0) else 2 if (n, i) == (0, 1) else 0,
            })
            for _ in range(i + 1):
                db.record_play(path)
    db.add_folder(str(music))
    db.set_liked(str(music / "Aurora Vale" / "Northern Lights" / "01.flac"), True)
    db.set_rating(str(music / "Blue Harbor" / "Tidal" / "02.flac"), 4)
    pid = db.create_playlist("Evening")
    db.playlist_add(pid, [str(music / "Aurora Vale" / "Northern Lights" / "02.flac")])
    db.commit()
    db.close()


def seed_varied(tmp_path):
    """More of a real collection on top of seed(): five formats and artists with long names, all played this
    month, so legends and rows have something to wrap and crowd."""
    music = tmp_path / "Music"
    db = Database(tmp_path / "library.db")
    names = ("The Extraordinarily Long Named Orchestra", "Midnight Cathedral Choir", "Sunset Boulevard Ensemble",
             "Quiet Static", "Lowercase Afternoon Radio")
    for n, (artist, fmt) in enumerate(zip(names, ("MP3", "M4A", "AAC", "OGG", "OPUS"))):
        for i in range(3):
            path = str(music / artist / "Album" / f"{i + 1:02d}.{fmt.lower()}")
            db.upsert_track({
                "path": path, "mtime": 0, "size": 1, "title": f"Track {n}{i}", "artist": artist,
                "album_artist": artist, "aa_tag": 1, "album": f"Album of {artist}", "album_key": f"v{n}",
                "track_no": i + 1, "disc_no": 0, "year": 2010 + n, "genre": "Ambient", "duration": 200.0 + i,
                "fmt": fmt, "codec": fmt, "bitrate": 256_000, "sample_rate": 44100,
            })
            for _ in range(5 + n):
                db.record_play(path)
    db.commit()
    db.close()


@pytest.fixture
def app_window(qapp, tmp_path, monkeypatch, request):
    """The whole window over the seeded library (or, parametrized with "empty", none: a first start), with page
    transitions off."""
    from conftest import wait_for

    empty = getattr(request, "param", None) == "empty"
    varied = getattr(request, "param", None) == "varied"

    from hallucinate import scrobbling
    from hallucinate.discord import DiscordPresence
    from hallucinate.headphones import HeadphoneFinder
    from hallucinate.library import Library
    from hallucinate.listenbrainz import ListenBrainzScrobbler
    from hallucinate.lyricsctl import LyricsController
    from hallucinate.metaedit import MetadataEditor
    from hallucinate.player import Player
    from hallucinate.podcasts import Podcasts
    from hallucinate.replaygain import ReplayGainAnalyzer
    from hallucinate.scrobbling import LastFmScrobbler
    from hallucinate.servers import Servers
    from hallucinate.shell import DesktopShell
    from hallucinate.spectrogram import Spectrograms
    from hallucinate.stations import Stations
    from hallucinate.themes import ThemeManager
    from hallucinate.userlib import UserLibrary

    for name in ("get_password", "set_password", "delete_password"):
        monkeypatch.setattr(scrobbling.keyring, name, lambda *_: None)
    QQuickStyle.setStyle(QML_STYLE)
    if not empty:
        seed(tmp_path)
    if varied:
        seed_varied(tmp_path)
    db_path = tmp_path / "library.db"
    library = Library(db_path, tmp_path / "art")
    player = Player(session_file=tmp_path / "session.json")
    user_lib = UserLibrary(db_path, player)
    objects = {
        "library": library, "player": player, "userLib": user_lib,
        "scrobbler": LastFmScrobbler(player, tmp_path / "data"),
        "listenbrainz": ListenBrainzScrobbler(player, tmp_path / "data", user_lib),
        "metaEditor": MetadataEditor(db_path, tmp_path / "art"),
        "lyricsCtl": LyricsController(db_path, player),
        "replayGain": ReplayGainAnalyzer(db_path),
        "headphones": HeadphoneFinder(tmp_path / "cache", player),
        "shell": DesktopShell(qapp, player, QIcon()),
        "discord": DiscordPresence(player),
        "themeManager": ThemeManager(tmp_path / "config", player),
        "stations": Stations(tmp_path / "streams.db", tmp_path / "cache", player),
        "servers": Servers(db_path, tmp_path / "art", player),
        "podcasts": Podcasts(tmp_path / "streams.db", tmp_path / "data", tmp_path / "cache", player),
        "spectrograms": Spectrograms(db_path, tmp_path / "cache"),
    }
    from hallucinate.bios import ArtistBios
    from hallucinate.onlinesources import OnlineSources

    objects["sources"] = OnlineSources(lambda: "")
    objects["artistBios"] = ArtistBios(db_path, objects["sources"])
    from hallucinate.similar import SimilarArtists

    objects["similarArtists"] = SimilarArtists(db_path, objects["sources"], library)
    from hallucinate.offline import OfflineCopies

    objects["serverCopies"] = OfflineCopies(db_path, tmp_path / "copies")
    from hallucinate.webserver import WebRemote

    objects["webRemote"] = WebRemote(tmp_path / "data", tmp_path / "thumbs", player, library, user_lib)
    from hallucinate.cast import Casting

    objects["casting"] = Casting(player)
    from hallucinate.handoff import Handoff

    objects["handoff"] = Handoff(player, library, objects["webRemote"])
    from hallucinate.discover import Discover

    objects["discover"] = Discover(db_path, player, user_lib, objects["shell"])
    from hallucinate.lbplaylists import ListenBrainzPlaylists

    objects["lbPlaylists"] = ListenBrainzPlaylists(db_path, tmp_path / "data", objects["listenbrainz"], player, user_lib,
                                                   objects["shell"])
    from hallucinate.alarm import Alarm

    objects["alarm"] = Alarm(player, user_lib)
    from hallucinate.likethis import SoundsLike

    objects["soundsLike"] = SoundsLike(db_path, player, user_lib, objects["shell"], battery=lambda: False, autostart=False)
    from hallucinate.discoveronline import OnlineDiscover

    objects["onlineDiscover"] = OnlineDiscover(db_path, tmp_path / "data", player, objects["shell"], None, autostart=False)
    from hallucinate.i18n import Translations

    objects["i18n"] = Translations(qapp)
    engine = QQmlApplicationEngine()
    objects["i18n"].setEngine(engine)
    for key, value in objects.items():
        engine.rootContext().setContextProperty(key, value)
    from pathlib import Path

    qml_dir = Path(__file__).parents[1] / "hallucinate" / "qml"
    engine.addImportPath(str(qml_dir))
    warnings = []
    engine.warnings.connect(lambda ws: warnings.extend(str(w) for w in ws))
    engine.load(QUrl.fromLocalFile(str(qml_dir / "main.qml")))
    window = engine.rootObjects()[0]
    window.resize(1100, 1600)  # tall, so long pages are drawn further down
    stack = window.findChild(QObject, "pageStack")
    for transition in ("pushEnter", "pushExit", "popEnter", "popExit", "replaceEnter", "replaceExit"):
        stack.setProperty(transition, None)  # pages appear at once, so each is drawn settled
    if empty:
        assert wait_for(lambda: library.ready)
    else:
        assert wait_for(lambda: library.trackCount == (23 if varied else 8) and user_lib.topArtists.count > 0)
        player.playList(library.allTracks()[:3], 0)
        player.pause()

    yield window, objects, warnings
    # what the test left queued (a resize above all: the overlay lays its popups out again) is handled while
    # every item is still there; handled as the window goes, it could reach one being torn down (a crash)
    for _ in range(5):
        qapp.processEvents()
    # and what it left to delete (deleteLater outside an event loop waits for an explicit flush): gone now, while
    # its engine and window stand
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    window.close()
    del stack, window
    qapp.processEvents()
    for obj in objects.values():
        if hasattr(obj, "shutdown"):
            obj.shutdown()
    release_qml(engine)  # (the window's items and textures, now and not in some later test)


def test_every_page_in_every_theme(qapp, app_window):
    window, objects, warnings = app_window
    manager = objects["themeManager"]

    def invoke(method, *args):
        assert QMetaObject.invokeMethod(window, method, Qt.ConnectionType.DirectConnection,
                                        *[Q_ARG("QVariant", a) for a in args]), method

    def settle():
        for _ in range(3):
            qapp.processEvents()

    def screens():
        for page in PAGES:
            invoke("go", page)
            settle()
            yield page
        invoke("go", "albums")
        invoke("openAlbum", "k0")
        settle()
        yield "album"
        invoke("openArtist", "Aurora Vale")
        settle()
        yield "artist"
        invoke("openGenre", "Dream Pop")
        settle()
        yield "genre"
        objects["shell"].setUiValue("albumsView", "genres")  # a fresh Albums page opens on its Genres view
        invoke("go", "home")
        invoke("go", "albums")
        settle()
        yield "albums by genre"
        objects["shell"].setUiValue("albumsView", "grid")
        invoke("go", "home")
        window.setProperty("queueOpen", True)
        settle()
        yield "queue"
        window.setProperty("queueOpen", False)
        now_playing = window.findChild(QObject, "nowPlayingView")
        now_playing.setProperty("open", True)
        now_playing.setProperty("lyricsMode", True)
        settle()
        yield "now playing"
        now_playing.setProperty("open", False)
        now_playing.setProperty("lyricsMode", False)
        welcome = window.findChild(QObject, "welcome")
        for step in (0, 1, 2, 3):
            welcome.setProperty("open", True)
            welcome.setProperty("step", step)
            settle()
            yield f"welcome {step + 1}"
        welcome.setProperty("open", False)
        settle()
        dialog = window.findChild(QObject, "updateDialog")
        QMetaObject.invokeMethod(dialog, "open")
        settle()
        yield "update dialog"
        QMetaObject.invokeMethod(dialog, "close")
        settle()
        dialog = window.findChild(QObject, "closeDialog")
        QMetaObject.invokeMethod(dialog, "open")
        settle()
        yield "close dialog"
        QMetaObject.invokeMethod(dialog, "close")
        settle()
        # a menu with a row under the pointer: that row was drawn white on white in dark themes
        menu = window.findChild(QObject, "albumMenu")
        QMetaObject.invokeMethod(menu, "show", Q_ARG("QVariant", ["k0"]), Q_ARG("QVariant", "Northern Lights"),
                                 Q_ARG("QVariant", "Aurora Vale"))
        menu.setProperty("x", 300)
        menu.setProperty("y", 120)
        menu.setProperty("currentIndex", 1)
        settle()
        yield "album menu"
        QMetaObject.invokeMethod(menu, "close")
        settle()
        editor = window.findChild(QObject, "tagEditor")
        QMetaObject.invokeMethod(editor, "editAlbum", Q_ARG("QVariant", "k0"))
        settle()
        yield "edit album"
        QMetaObject.invokeMethod(editor, "reject")
        settle()
        dialog = window.findChild(QObject, "trashAlbumsDialog")
        dialog.setProperty("what", "“Northern Lights”")
        QMetaObject.invokeMethod(dialog, "open")
        settle()
        yield "trash dialog"
        QMetaObject.invokeMethod(dialog, "close")
        settle()

    problems = []
    for theme in manager.availableThemes:
        assert manager.selectTheme(theme)
        from PySide6.QtTest import QTest

        QTest.qWait(260)  # theme colours fade over ~220 ms
        dark = manager.bg.lightnessF() < 0.5
        for screen in screens():
            QTest.qWait(40 if screen.startswith(("now", "welcome")) else 0)
            if dark and screen != "welcome 2":  # the theme picker shows light themes' tiles on purpose
                blocks = white_blocks(window.grabWindow())
                if blocks:
                    problems.append(f"{theme} / {screen}: {len(blocks)} white blocks, first at {blocks[0]}")
            if warnings:
                problems.append(f"{theme} / {screen}: {warnings[:2]}")
                warnings.clear()
    assert not problems, "\n".join(problems[:20])


def test_search_results_draw_without_per_row_python_reads(qapp, app_window, monkeypatch):
    """Each read from Python while drawing waits for any worker thread busy in Python, so search results (rebuilt
    on every keystroke) must come over as one plain list, with likes and the playing song looked up once."""
    from conftest import wait_for

    from hallucinate.models import DictModel

    window, objects, warnings = app_window
    library = objects["library"]
    reads = []
    original = DictModel.data
    monkeypatch.setattr(DictModel, "data", lambda self, index, role=0: reads.append(role) or original(self, index, role))

    def items():  # every item in the window, walked without a recursive closure (cycles hold QObjects)
        stack = [window.contentItem()]
        while stack:
            item = stack.pop()
            yield item
            stack.extend(item.childItems())

    def visible_rows():
        return [i for i in items() if i.objectName() == "trackRow" and i.isVisible()]

    field = next(i for i in items() if "Search" in str(i.property("placeholderText") or ""))
    field.setProperty("text", "song")
    assert wait_for(lambda: len(library.searchResults["tracks"]) == 8 and len(visible_rows()) == 8)
    for _ in range(5):
        qapp.processEvents()
    assert reads == []  # nothing per row from the Python models
    liked = {r.property("title"): r.property("liked") for r in visible_rows()}
    assert liked["Song 00"] and not liked["Song 01"]  # likes still shown (seed() likes Song 00)
    player = objects["player"]
    playing = player.current.get("path") if player.hasTrack else None
    assert [r.property("path") for r in visible_rows() if r.property("current")] == ([playing] if playing else [])
    assert not warnings, warnings[:3]
    del field


def test_albums_select_menu_and_remove(qapp, app_window):
    """Ctrl+click selects albums, the bar counts them, right-click opens the album menu, and removing goes
    through its confirmation."""
    from conftest import wait_for
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    library = objects["library"]
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "albums"))

    def items():
        stack = [window.contentItem()]
        while stack:
            item = stack.pop()
            yield item
            stack.extend(item.childItems())

    def named(name):
        return [i for i in items() if i.objectName() == name and i.isVisible()]

    assert wait_for(lambda: len(named("albumCard")) == 2)
    cards = sorted(named("albumCard"), key=lambda c: c.mapToScene(c.position()).x())

    def click(card, button=Qt.MouseButton.LeftButton, mods=Qt.KeyboardModifier.NoModifier):
        p = card.mapToScene(card.position())
        QTest.mouseClick(window, button, mods, QPoint(int(p.x() + 40), int(p.y() + 40)))

    for card in cards:
        click(card, mods=Qt.KeyboardModifier.ControlModifier)
    bar = named("selectionBar")
    assert wait_for(lambda b=bar[0]: b.property("shown"))
    assert next(i for i in items() if i.objectName() == "selectionCount").property("text") == "2 albums selected"

    click(cards[0], Qt.MouseButton.RightButton)
    menu = window.findChild(QObject, "albumMenu")
    assert wait_for(lambda m=menu: m.property("visible"))
    keys = menu.property("keys").toVariant()
    assert len(keys) == 2  # right-clicking a selected album acts on the whole selection
    QMetaObject.invokeMethod(menu, "close")

    dialog = window.findChild(QObject, "removeAlbumsDialog")
    dialog.setProperty("keys", keys)
    QMetaObject.invokeMethod(dialog, "accept")
    assert wait_for(lambda: library.trackCount == 0 and library.hiddenCount == 8, timeout=5)
    for _ in range(5):
        qapp.processEvents()
    assert not warnings, warnings[:3]
    del bar, cards, menu, dialog


def test_timeline_year_shows_two_lines_until_asked(qapp, app_window, tmp_path):
    """A year with many albums shows two lines of covers and a "Show all" button for the rest."""
    from conftest import wait_for
    from PySide6.QtCore import QPointF
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    library = objects["library"]
    db = Database(tmp_path / "library.db")
    for i in range(40):
        db.upsert_track({
            "path": str(tmp_path / "Music" / "Busy" / f"{i}.flac"), "mtime": 0, "size": 1, "title": f"B{i}",
            "artist": "Busy", "album_artist": "Busy", "aa_tag": 1, "album": f"Busy {i:02d}", "album_key": f"busy{i}",
            "track_no": 1, "disc_no": 0, "year": 2001, "genre": "", "duration": 100.0, "fmt": "FLAC",
            "codec": "FLAC", "bitrate": 900_000, "sample_rate": 44100,
        })
    db.commit()
    db.close()
    library.reload()
    assert wait_for(lambda: library.albumCount == 42)

    def visible(name):
        stack, found = [window.contentItem()], []
        while stack:
            item = stack.pop()
            if item.objectName() == name and item.isVisible():
                found.append(item)
            stack.extend(item.childItems())
        return found

    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "albums"))
    assert wait_for(lambda: len(visible("albumCard")) > 2)  # the grid has finished building before switching
    window.findChild(QObject, "pageStack").property("currentItem").setProperty("view", "timeline")
    assert wait_for(lambda: len(visible("timelineMore")) == 1)  # 2001 (41 albums) is busy; 2000 (one) isn't
    button = visible("timelineMore")[0]
    assert button.property("text") == "Show all 41"
    p = button.mapToScene(QPointF(button.width() / 2, button.height() / 2))
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p.toPoint())
    assert wait_for(lambda: not visible("timelineMore"))
    assert not warnings, warnings[:3]
    del button


def test_track_info_badges_never_draw_empty(qapp, app_window):
    """With "Show track info" on, a list that doesn't know a song's format (the artist page's Most played did
    not) must not draw an empty pill after the title."""
    from conftest import wait_for

    window, objects, warnings = app_window
    player = objects["player"]
    player.setShowTrackInfo(True)
    try:
        QMetaObject.invokeMethod(window, "openArtist", Qt.ConnectionType.DirectConnection,
                                 Q_ARG("QVariant", "Aurora Vale"))

        def badges():
            stack, found = [window.contentItem()], []
            while stack:
                item = stack.pop()
                if item.property("formatName") is not None and item.property("spokenLabel") is not None \
                        and item.isVisible():
                    found.append(item)
                stack.extend(item.childItems())
            return found

        assert wait_for(lambda: len(badges()) >= 4)
        assert all(b.property("label") for b in badges()), [b.property("label") for b in badges()]
        assert any("FLAC" in b.property("label") for b in badges())
        assert not warnings, warnings[:3]
    finally:
        player.setShowTrackInfo(False)


@pytest.mark.parametrize("app_window", ["empty"], indirect=True)
def test_first_start_pages_explain_themselves(qapp, app_window):
    """With no music yet, every page still draws cleanly, and the library pages say what to do."""
    window, objects, warnings = app_window
    manager = objects["themeManager"]

    def visible_named(name):
        stack, found = [window.contentItem()], []
        while stack:
            item = stack.pop()
            if item.objectName() == name and item.isVisible():
                found.append(item)
            stack.extend(item.childItems())
        return found

    for theme in ("Hallucinate", "Light"):
        assert manager.selectTheme(theme)
        for page in PAGES:
            QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", page))
            for _ in range(3):
                qapp.processEvents()
            if page in ("albums", "artists", "songs"):
                found = visible_named("noMusic")
                assert found, page
                assert found[0].property("actionText") == "Open Settings"
    assert not warnings, warnings[:3]


def test_a_crash_last_time_is_offered_as_a_report(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    shell = objects["shell"]
    shell.setCrashReport("Crash:\nFatal Python error: Segmentation fault\n  File \"player.py\", line 1", True)
    dlg = window.findChild(QObject, "crashDialog")
    assert wait_for(lambda: dlg.property("opened"))
    assert dlg.property("title") == "Hallucinate closed unexpectedly"
    QMetaObject.invokeMethod(dlg, "accept")
    assert wait_for(lambda: shell.crashReport == "")
    copied = qapp.clipboard().text()
    assert copied.startswith("Hallucinate ") and "Previous run" in copied and "Segmentation fault" in copied
    assert not [w for w in warnings if "ConfirmDialog" in w or "main.qml" in w], warnings


def test_nothing_is_drawn_under_now_playing(qapp, app_window):
    """Once Now Playing has faded in, the window under it is hidden and the backdrop stops drifting, so an
    open Now Playing costs only itself (and nothing at all while paused)."""
    from conftest import wait_for

    window, objects, warnings = app_window
    view = window.findChild(QObject, "nowPlayingView")
    ambience = window.findChild(QObject, "ambience")
    page = window.findChild(QObject, "pageStack")
    assert ambience.property("visible") and page.property("visible")
    view.setProperty("open", True)
    assert wait_for(lambda: view.property("covering"))
    assert not ambience.property("visible") and not ambience.property("animated")
    assert not page.property("visible")
    view.setProperty("open", False)
    assert wait_for(lambda: page.property("visible") and ambience.property("visible"))


def test_a_retro_theme_opens_now_playing_as_the_deck(qapp, app_window):
    """Hi-Fi Deck and Beige Box open Now Playing as the Deck (a 90s hi-fi front panel); the cassette button
    switches between it and the usual view, and its keys drive the player. No QML warnings on the way."""
    from conftest import wait_for

    window, objects, warnings = app_window
    player, manager = objects["player"], objects["themeManager"]
    view = window.findChild(QObject, "nowPlayingView")
    assert manager.selectTheme("Hi-Fi Deck")
    view.setProperty("open", True)
    assert wait_for(lambda: find_item(window, "deckView") is not None)
    assert view.property("deck")
    assert wait_for(lambda: find_item(window, "deckDisplay").property("visible"))  # (once it has faded in)
    shuffled = player.shuffle
    QMetaObject.invokeMethod(find_item(window, "deckShuffle"), "activated")
    assert player.shuffle != shuffled
    QMetaObject.invokeMethod(view, "setDeck", Q_ARG("QVariant", False))  # your choice beats the theme's
    assert wait_for(lambda: find_item(window, "deckView") is None)
    QMetaObject.invokeMethod(view, "setDeck", Q_ARG("QVariant", True))
    assert wait_for(lambda: find_item(window, "deckView") is not None)
    view.setProperty("open", False)
    objects["shell"].setUiValue("nowPlayingDeck", "")  # back to "as the theme says", for the tests after
    view.setProperty("deckChoice", "")
    assert manager.selectTheme("Hallucinate")
    qapp.processEvents()
    assert not warnings, warnings


def test_sidebar_icons_stay_put_as_it_collapses(qapp, app_window):
    """Collapsing the sidebar, the icons at the bottom (Settings, the toggle) and the Playlists button used to jump
    to the middle of their still-wide buttons and slide back. Every icon stays by the left edge throughout."""
    import time

    window, objects, warnings = app_window
    shell = objects["shell"]
    toggle = find_item(window, "sidebarToggle")
    glyph = next(c for c in toggle.childItems() if c.objectName() == "railGlyph")
    shell.setSidebarCollapsed(False)
    qapp.processEvents()
    shell.setSidebarCollapsed(True)
    seen, t0 = [], time.time()
    while time.time() - t0 < 0.5:
        qapp.processEvents()
        seen.append(glyph.property("x"))
        time.sleep(0.01)
    shell.setSidebarCollapsed(False)
    qapp.processEvents()
    assert max(seen) <= 14.5 and min(seen) >= 12, seen
    assert not warnings, warnings


def test_the_player_cover_can_spin_like_a_record(qapp, app_window):
    """Settings → Appearance → "Covers in the player bar and mini player" (#135): a round record that turns while
    playing; back to a still square, upright, when switched off."""
    from conftest import wait_for

    window, objects, warnings = app_window
    shell = objects["shell"]
    cover = find_item(window, "barCover")
    assert cover.property("radius") < cover.property("width") / 2
    shell.setUiValue("spinningArt", "1")
    assert wait_for(lambda: cover.property("radius") == cover.property("width") / 2)
    cover.setProperty("rotation", 40)  # (as if it had turned a little)
    shell.setUiValue("spinningArt", "0")
    assert wait_for(lambda: cover.property("radius") < cover.property("width") / 2 and cover.property("rotation") == 0)
    shell.setUiValue("spinningArt", "")
    qapp.processEvents()
    assert not warnings, warnings


def test_the_neon_theme_loads_only_when_chosen(qapp, app_window):
    """Afterimage's overlay, edges and cockpit/terminal Now Playing exist only in a neon theme: in any other,
    nothing of it is made. In it, the cockpit and the terminal both show the song, and Classic gives the usual
    view back. No QML warnings on the way."""
    from conftest import wait_for

    window, objects, warnings = app_window
    shell, manager = objects["shell"], objects["themeManager"]
    view = window.findChild(QObject, "nowPlayingView")

    def neon_items():
        return [o for o in window.findChildren(QObject) if o.objectName() in ("neonOverlay", "neonNowPlaying")]

    assert manager.selectTheme("Hallucinate")
    qapp.processEvents()
    assert neon_items() == []
    view.setProperty("open", True)
    assert wait_for(lambda: view.property("covering"))
    assert find_item(window, "neonNowPlaying") is None and not view.property("neonView")
    view.setProperty("open", False)

    shell.setUiValue("neonTitleCard", "0")
    assert manager.selectTheme("Afterimage")
    assert wait_for(lambda: find_item(window, "neonOverlay") is not None)
    view.setProperty("open", True)
    assert wait_for(lambda: find_item(window, "neonNowPlaying") is not None)
    assert wait_for(lambda: find_item(window, "neonTitle") is not None)
    shell.setUiValue("neonNowPlaying", "terminal")
    assert wait_for(lambda: find_item(window, "terminalPane_now") is not None)
    assert "title" in find_item(window, "terminalPane_now").property("text")
    # the terminal's console: commands drive the player, panes pin and unpin, mistakes say so
    term = find_item(window, "neonTerminal")
    player = objects["player"]

    def run(line):
        QMetaObject.invokeMethod(term, "run", Q_ARG("QVariant", line))
        qapp.processEvents()

    def said():
        return [plain(o)["t"] for o in plain(term.property("out"))]

    run("vol 40")
    assert abs(player.volume - 0.4) < 0.01 and "volume 40%" in said()
    run("vol +10")
    assert abs(player.volume - 0.5) < 0.01
    run("pin signal")
    assert wait_for(lambda: find_item(window, "terminalPane_signal") is not None)
    run("unpin signal")
    assert wait_for(lambda: find_item(window, "terminalPane_signal") is None)
    run("whoami")
    assert any("library  :" in line for line in said())
    run("frobnicate")
    assert said()[-1] == "frobnicate: command not found (try help)"
    run("help")
    assert any("pin <pane>" in line for line in said())
    run("top week")
    assert any("most played, this week" in line for line in said())
    run("history 3")
    run("eq off")
    assert said()[-1] == "equaliser off"
    run("out")
    assert any("in use" in line for line in said())
    run("cmds")
    assert any("eq off" in line for line in said())
    # round three: numbered search results to play or queue, albums and artists by name, a rescan to watch
    run("search aurora")
    assert any(line.strip().startswith("1") and "Aurora Vale" in line for line in said())
    assert said()[-1].startswith("play <n>")
    found = plain(term.property("found"))
    album_at = next(i for i, x in enumerate(found) if x["kind"] == "album") + 1
    run(f"play {album_at}")
    assert said()[-1] == "playing: Northern Lights · Aurora Vale (2000)"
    run("queue 1")
    assert said()[-1].startswith("queued: ")
    run(f"queue {album_at}")
    assert said()[-1].startswith("albums play straight away")
    run("play 99")
    assert said()[-1] == f"pick 1 to {len(found)}"
    run("artist blue harbor")
    assert said()[-1] == "playing: Blue Harbor"
    run("album tidal")
    assert said()[-1] == "playing: Tidal · Blue Harbor"
    run("f nothing-like-this")
    assert "nothing found" in said()[-1]
    run("scan")
    assert said()[-1] == "scanning your music folders..."
    assert wait_for(lambda: said()[-1].startswith("scan done:"), timeout=10)
    before = len(said())
    run("m")  # an alias (mute), and again to unmute
    run("m")
    assert not any("command not found" in line for line in said()[before:])
    run("clear")
    assert said() == []
    shell.setUiValue("neonNowPlaying", "classic")
    assert wait_for(lambda: find_item(window, "neonNowPlaying") is None)
    view.setProperty("open", False)

    assert manager.selectTheme("Hallucinate")
    assert wait_for(lambda: find_item(window, "neonOverlay") is None)
    for key in ("neonNowPlaying", "neonTitleCard"):
        shell.setUiValue(key, "")
    player.setVolume(0.8)
    qapp.processEvents()
    assert not warnings, warnings


def test_everything_clickable_has_a_name_for_screen_readers(qapp, app_window):
    """Walk every page the way a screen reader sees it: anything that can be clicked, typed into or slid must
    be (or sit within three levels of) an element with a role and a spoken name."""
    from PySide6.QtGui import QAccessible
    from PySide6.QtQml import QQmlEngine

    window, objects, warnings = app_window
    QAccessible.setActive(True)
    role = QAccessible.Role
    spoken = {role.Button, role.CheckBox, role.RadioButton, role.ComboBox, role.Slider, role.EditableText,
              role.Link, role.ListItem, role.Cell, role.MenuItem, role.PageTab, role.Row, role.SpinBox,
              role.ProgressBar, role.ScrollBar, role.StaticText, role.Graphic, role.Pane, role.Grouping, role.List}

    def named(item):
        for _ in range(4):
            if item is None:
                return False
            iface = QAccessible.queryAccessibleInterface(item)
            if iface and iface.role() in spoken and (
                    iface.text(QAccessible.Text.Name) or iface.text(QAccessible.Text.Description)):
                return True  # (Qt withholds a password field's name, so those carry it as the description)
            item = item.parentItem()
        return False

    missing = set()

    def walk(item, where):
        for child in item.childItems():
            if not child.isVisible():
                continue
            cls = child.metaObject().className()
            # (a MouseArea taking no buttons only takes the wheel, as a shelf's does: nothing to click or name)
            clickable = cls.startswith("QQuickMouseArea") and child.isEnabled() \
                and child.property("acceptedButtons") != Qt.MouseButton.NoButton
            interactive = clickable or child.property("activeFocusOnTab") \
                or any(k in cls for k in ("TextField", "Slider", "ComboBox", "Switch", "CheckBox"))
            if interactive and not named(child):
                ctx = QQmlEngine.contextForObject(child) or QQmlEngine.contextForObject(child.parentItem())
                parent = child.parentItem()
                missing.add(f"{where}: {ctx.baseUrl().fileName() if ctx else '?'} "
                            f"{cls.split('_QML')[0]} in {parent.metaObject().className().split('_QML')[0]}")
            walk(child, where)

    def invoke(method, *args):
        QMetaObject.invokeMethod(window, method, Qt.ConnectionType.DirectConnection,
                                 *[Q_ARG("QVariant", a) for a in args])

    def visit(where):
        for _ in range(4):
            qapp.processEvents()
        walk(window.contentItem(), where)

    for page in PAGES:
        invoke("go", page)
        visit(page)
    def dialog(name, where, opener=None):
        dlg = window.findChild(QObject, name)
        assert dlg is not None, name
        if opener:
            opener(dlg)
        else:
            QMetaObject.invokeMethod(dlg, "open")
        from conftest import wait_for
        assert wait_for(lambda: dlg.property("opened")), name
        visit(where)
        QMetaObject.invokeMethod(dlg, "close")
        assert wait_for(lambda: not dlg.property("visible")), name

    with listening_extras(objects):
        stations = objects["stations"]
        stations._db.log_radio_song(stations._db.stations()[0]["id"], "FM", "Enduser", "Death Vest")
        stations.logChanged.emit()
        for page, dlg in (("stations", "addStationDialog"), ("podcasts", "followDialog")):
            invoke("go", page)
            visit(page)
            dialog(dlg, dlg)
        invoke("openPodcast", 1)
        visit("podcast")
        dialog("showSettings", "show settings")
    editor, library = objects["metaEditor"], objects["library"]
    album = library.albums.get(0)
    editor._genres["proposals"] = [{"album_key": album["album_key"], "album": album["album"], "artist": "A",
                                    "genre": "IDM", "genres": ["IDM", "Ambient"], "source": "artist", "songs": 2}]
    editor.genresChanged.emit()
    invoke("go", "health")
    visit("health")
    dialog("genreReview", "genre review")
    editor.clearGenreProposals()
    for kind, extra in (("year", {"year": 1999}), ("numbers", {"tracks": [{"path": "/x/1.mp3", "title": "One", "track_no": 1, "disc_no": 0}]}),
                        ("untagged", {"album": "Record", "paths": ["/x/1.mp3"], "folder": "/x", "fill_artist": True, "fill_album": True})):
        editor._fixes.update(kind=kind, proposals=[{"kind": kind, "key": album["album_key"] if kind != "untagged" else "/x",
                                                   "title": album["album"], "artist": "A", "songs": 2, "source": "names",
                                                   "note": "/x", **extra}])
        editor.fixesChanged.emit()
        dialog("fixReview", "fix review " + kind)
    editor.clearFixProposals()
    dialog("tagEditor", "edit album", lambda d: QMetaObject.invokeMethod(d, "editAlbum", Q_ARG("QVariant", album["album_key"])))
    invoke("go", "settings")
    dialog("themeEditor", "theme editor")
    dialog("whatsNewDialog", "what's new")
    shell = objects["shell"]
    shell._whats_new_dismissed = False
    invoke("go", "albums")
    albums = window.findChild(QObject, "pageStack").property("currentItem")
    for view in ("grid", "colour", "timeline"):
        albums.setProperty("view", view)
        visit(f"albums ({view})")
    albums.setProperty("view", "grid")
    invoke("openAlbum", "k0")
    visit("album")
    invoke("openArtist", "Aurora Vale")
    visit("artist")
    window.setProperty("queueOpen", True)
    visit("queue")
    window.setProperty("queueOpen", False)
    from conftest import wait_for

    now_playing = window.findChild(QObject, "nowPlayingView")
    now_playing.setProperty("open", True)
    assert wait_for(lambda: now_playing.property("covering"))
    visit("now playing")
    assert not missing, "\n".join(sorted(missing))


def test_library_health_items_open_their_usual_menus(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "health"))
    qapp.processEvents()
    page = window.findChild(QObject, "pageStack").property("currentItem")
    album_menu = window.findChild(QObject, "albumMenu")
    track_menu = window.findChild(QObject, "trackMenu")
    track = objects["library"].allTracks()[0]

    QMetaObject.invokeMethod(page, "menuFor", Qt.ConnectionType.DirectConnection,
                             Q_ARG("QVariant", {"kind": "album"}),
                             Q_ARG("QVariant", {"album_key": track["album_key"], "album": track["album"],
                                                "album_artist": track["album_artist"]}))
    assert wait_for(lambda: album_menu.property("opened"))
    assert plain(album_menu.property("keys")) == [track["album_key"]]
    QMetaObject.invokeMethod(album_menu, "close")
    assert wait_for(lambda: not album_menu.property("opened"))

    QMetaObject.invokeMethod(page, "menuFor", Qt.ConnectionType.DirectConnection,
                             Q_ARG("QVariant", {"kind": "track"}),
                             Q_ARG("QVariant", {"path": track["path"], "title": track["title"]}))
    assert wait_for(lambda: track_menu.property("opened"))
    assert track_menu.property("path") == track["path"]
    assert plain(track_menu.property("info"))["album_key"] == track["album_key"]
    remove = window.findChild(QObject, "trackRemove")
    assert remove.property("enabled")
    QMetaObject.invokeMethod(track_menu, "close")
    assert not [w for w in warnings if "HealthPage" in w or "TrackMenu" in w], warnings


def test_an_artists_menu_removes_their_songs_after_asking(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    library = objects["library"]
    track = library.allTracks()[0]
    artist = track["album_artist"]
    theirs = library.artistPaths(artist)
    before = library.trackCount
    assert theirs and track["path"] in theirs and len(theirs) < before

    menu = window.findChild(QObject, "collectionMenu")
    QMetaObject.invokeMethod(menu, "showArtist", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", artist))
    assert wait_for(lambda: menu.property("opened"))
    QMetaObject.invokeMethod(window.findChild(QObject, "collectionRemove"), "triggered")
    dialog = window.findChild(QObject, "removeAlbumsDialog")
    assert wait_for(lambda: dialog.property("opened"))
    assert dialog.property("songs") is True and artist in dialog.property("what")
    QMetaObject.invokeMethod(dialog, "accept")
    assert wait_for(lambda: library.trackCount == before - len(theirs), timeout=10)
    assert library.hiddenCount == len(theirs)
    assert not [w for w in warnings if "CollectionMenu" in w or "main.qml" in w], warnings


def test_back_and_forward_like_a_browser(qapp, app_window):
    """Back and Forward walk the pages visited, across sections too; Back reuses the page underneath."""

    window, objects, warnings = app_window
    stack = window.findChild(QObject, "pageStack")
    track = objects["library"].allTracks()[0]

    def call(name, *args):
        QMetaObject.invokeMethod(window, name, Qt.ConnectionType.DirectConnection,
                                 *[Q_ARG("QVariant", a) for a in args])
        for _ in range(3):
            qapp.processEvents()

    def where():
        item = stack.property("currentItem")
        return item.property("albumKey") or item.property("artistName") or window.property("section")

    call("go", "albums")
    call("openAlbum", track["album_key"])
    call("go", "stats")
    call("openArtist", track["album_artist"])
    assert where() == track["album_artist"]
    call("goBack")
    assert where() == "stats"
    call("goBack")
    assert where() == track["album_key"]
    album_page = stack.property("currentItem")
    call("goBack")
    assert where() == "albums"
    call("goForward")
    assert where() == track["album_key"]
    call("goForward")
    call("goForward")
    assert where() == track["album_artist"]
    call("goForward")  # nothing further: stays
    assert where() == track["album_artist"]
    call("openAlbum", track["album_key"])  # a new visit drops what was ahead
    assert window.property("forwardRoutes").toVariant() == []
    assert album_page is not None
    call("openAlbum", track["album_key"])
    under = stack.property("currentItem")
    call("openArtist", track["album_artist"])
    before = under.property("revision")
    objects["library"]._detail_revision += 1
    objects["library"].detailChanged.emit()  # a reload: only the page on screen reads again now
    for _ in range(3):
        qapp.processEvents()
    assert under.property("revision") == before
    call("goBack")
    assert stack.property("currentItem") == under and under.property("revision") == before + 1  # caught up
    call("openPlaylist", 7, "Gone soon")
    call("go", "stats")
    call("forgetRoute", "playlist", 7)  # deleted: Back skips it
    call("goBack")
    assert where() == track["album_key"]
    assert not [w for w in warnings if "main.qml" in w], warnings


def test_mouse_side_buttons_navigate_and_other_clicks_pass_through(qapp, app_window):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    stack = window.findChild(QObject, "pageStack")
    track = objects["library"].allTracks()[0]
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "home"))
    QMetaObject.invokeMethod(window, "openAlbum", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", track["album_key"]))
    qapp.processEvents()

    def side_button(button):
        pos = QPointF(window.width() / 2, window.height() / 2)
        for kind in (QMouseEvent.Type.MouseButtonPress, QMouseEvent.Type.MouseButtonRelease):
            qapp.sendEvent(window, QMouseEvent(kind, pos, pos, button, button if kind == QMouseEvent.Type.MouseButtonPress
                                               else Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
        for _ in range(3):
            qapp.processEvents()

    side_button(Qt.MouseButton.BackButton)
    assert window.property("section") == "home" and stack.property("depth") == 1
    side_button(Qt.MouseButton.ForwardButton)
    assert stack.property("currentItem").property("albumKey") == track["album_key"]

    # an ordinary click still reaches the page: the sidebar's Settings entry opens Settings
    settings = next(o for o in window.findChildren(QObject) if o.property("text") == "Settings"
                    and o.metaObject().className().startswith("RailButton"))
    centre = settings.mapToScene(QPointF(settings.width() / 2, settings.height() / 2))
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(int(centre.x()), int(centre.y())))
    for _ in range(3):
        qapp.processEvents()
    assert window.property("section") == "settings"


import contextlib  # noqa: E402


@contextlib.contextmanager
def listening_extras(objects):
    """Internet radio and podcasts switched on, with a station and a show (long names included) to draw."""
    shell, stations, podcasts = objects["shell"], objects["stations"], objects["podcasts"]
    stations._db.add_station({"name": "A Station With An Exceedingly Long Name For Testing", "url": "http://127.0.0.1:9/s",
                              "tags": "ambient, chill, downtempo, electronic", "country": "Iceland", "codec": "MP3",
                              "bitrate": 128})
    stations.refresh()
    pid = podcasts._db.add_podcast({"title": "A Podcast Whose Title Goes On For Quite Some Time", "author": "Host",
                                    "feed_url": "https://x/feed", "description": "Notes " * 80})
    podcasts._db.merge_episodes(pid, [{"guid": str(i), "title": f"Episode {i} with a long and winding title " * 2,
                                       "url": f"https://x/{i}.mp3", "published": 1_900_000_000 + i, "duration": 1800}
                                      for i in range(3)])
    podcasts._db.set_position(1, 300)
    podcasts.reload()
    shell.setFeature("stations", True)
    shell.setFeature("podcasts", True)
    try:
        yield
    finally:
        shell.setFeature("stations", False)
        shell.setFeature("podcasts", False)


def overflowing(root):
    """What spills out of a card: visible things inside a GlassPanel that reach past its edges, unless something
    between them clips (a scrolling list, say) or they belong to a popup."""
    from PySide6.QtCore import QRectF
    from PySide6.QtQuick import QQuickItem

    found = []

    def name(item):
        return item.objectName() or item.metaObject().className().split("_QML")[0]

    def walk(item, panel, clipped):
        if not item.isVisible() or item.opacity() == 0:
            return
        cls = item.metaObject().className()
        if cls.startswith("GlassPanel"):
            panel, clipped = item, False
        elif panel is not None and not clipped and item.width() > 0 and item.height() > 0 \
                and not cls.startswith(("QQuickItem", "QQuickRepeater")):
            box = item.mapRectToItem(panel, QRectF(0, 0, item.width(), item.height()))
            if box.left() < -1 or box.top() < -1 or box.right() > panel.width() + 1 \
                    or box.bottom() > panel.height() + 1:
                text = item.property("text")
                found.append(f"{name(item)}{' “' + text + '”' if isinstance(text, str) and text else ''}"
                             f" spills out of {name(panel)} ({box.left():.0f},{box.top():.0f} "
                             f"{box.width():.0f}×{box.height():.0f} in {panel.width():.0f}×{panel.height():.0f})")
        if item.clip() or cls.startswith(("QQuickListView", "QQuickGridView", "QQuickFlickable", "QQuickPopupItem")):
            clipped = True
        for child in item.childItems():
            walk(child, panel, clipped)

    walk(root if isinstance(root, QQuickItem) else root.contentItem(), None, False)
    return found


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
@pytest.mark.parametrize("width", [760, 900, 1100, 1500, 3840])
def test_nothing_spills_out_of_its_card_at_any_width(qapp, app_window, width):
    """Tiled and half-screen windows: every card's contents stay inside the card on every page."""
    window, objects, warnings = app_window
    window.resize(width, 900)
    problems = []
    with listening_extras(objects):
        for page in PAGES + ("stations", "podcasts"):
            assert QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", page))
            for _ in range(4):
                qapp.processEvents()
            problems += [f"{page}: {p}" for p in overflowing(window)]
    assert not problems, "\n".join(problems[:25])


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
def test_pages_keep_to_a_readable_width_on_an_ultrawide_screen(qapp, app_window):
    """32:9 and 21:9 screens: pages of cards stay centred at a readable width instead of stretching."""
    from PySide6.QtCore import QRectF
    from PySide6.QtQuick import QQuickItem

    window, objects, warnings = app_window
    window.resize(3840, 1080)
    for page, name in (("home", "homeColumn"), ("stats", "statsColumn"), ("settings", "settings_appearance")):
        assert QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", page))
        for _ in range(4):
            qapp.processEvents()
        from conftest import wait_for

        stack = window.findChild(QQuickItem, "pageStack")
        assert wait_for(lambda: stack.width() > 3000, 5)
        # (an earlier copy of the page can linger until it's cleaned up: the one on screen is the widest)
        assert wait_for(lambda: max((i.width() for i in window.findChildren(QQuickItem, name)), default=0) > 1500, 5), page
        item = max(window.findChildren(QQuickItem, name), key=lambda i: i.width())
        box = item.mapRectToScene(QRectF(0, 0, item.width(), item.height()))
        assert box.width() <= 1960 + 1, (page, box)
        area = stack.mapRectToScene(QRectF(0, 0, stack.width(), stack.height()))
        assert abs((box.left() - area.left()) - (area.right() - box.right())) < 80, (page, box, area)


def past_the_edge(window):
    """Visible, unclipped things that reach past the window's right edge. Walked in QML: walking the item tree
    from Python can be handed a stale wrapper when many items come and go."""
    found = QMetaObject.invokeMethod(window, "pastTheEdge", Qt.ConnectionType.DirectConnection,
                                     Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", None), Q_ARG("QVariant", False),
                                     Q_ARG("QVariant", None), Q_ARG("QVariant", False))
    return plain(found) or []


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
@pytest.mark.parametrize("width", [760, 900])
def test_nothing_runs_off_a_narrow_window(qapp, app_window, width):
    window, objects, warnings = app_window
    window.resize(width, 700)

    def invoke(method, *args):
        assert QMetaObject.invokeMethod(window, method, Qt.ConnectionType.DirectConnection,
                                        *[Q_ARG("QVariant", a) for a in args]), method

    def screens():
        for page in PAGES + ("stations", "podcasts"):
            invoke("go", page)
            yield page
        invoke("openPodcast", 1)
        yield "podcast"
        invoke("openAlbum", "v0")
        yield "album"
        invoke("openArtist", "The Extraordinarily Long Named Orchestra")
        yield "artist"
        invoke("go", "home")
        window.setProperty("queueOpen", True)
        yield "queue"
        window.setProperty("queueOpen", False)

    problems = []
    with listening_extras(objects):
        for screen in screens():
            for _ in range(4):
                qapp.processEvents()
            if screen == "queue":
                __import__("conftest").wait_for(lambda: False, 0.4)  # the sidebar folds to icons to make room: let it finish
            problems += [f"{screen}: {p}" for p in past_the_edge(window)]
    assert not problems, "\n".join(problems[:400])


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
@pytest.mark.parametrize("width", [760, 945])
def test_the_update_row_wraps_while_an_update_installs(qapp, app_window, width):
    """Settings → About while an update downloads: the check box, Check now and Cancel stay inside the card."""
    window, objects, warnings = app_window
    updates = objects["shell"].updates
    if not updates.supported:
        pytest.skip("this copy doesn't check for updates")
    updates._kind, updates._installing = "appimage", True
    updates.changed.emit()
    try:
        window.resize(width, 700)
        assert QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
        for _ in range(4):
            qapp.processEvents()
        problems = overflowing(window) + past_the_edge(window)
        assert not problems, "\n".join(problems[:25])
    finally:
        updates._kind, updates._installing = "", False
        updates.changed.emit()


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
@pytest.mark.parametrize("width", [520, 600, 640, 700, 760, 860, 945, 1100, 1300])
def test_the_player_bar_parts_never_overlap(qapp, app_window, width):
    """The track info (title, format, stars, signal path), the transport and the controls on the right each
    keep to their own part of the bar, and the track info's badges stay inside it."""
    from PySide6.QtCore import QRectF
    from PySide6.QtQuick import QQuickItem

    window, objects, warnings = app_window
    objects["player"].setShowTrackInfo(True)  # a track is loaded already: show everything the info can hold
    window.resize(width, 700)
    for _ in range(6):
        qapp.processEvents()

    def box(name):
        item = window.findChild(QQuickItem, name)
        return item.mapRectToScene(QRectF(0, 0, item.width(), item.height()))

    info, transport, controls = box("barNowInfo"), box("barTransport"), box("barControls")
    buttons = window.findChild(QQuickItem, "barTransport").childItems()[0]  # the play, skip… row
    row = buttons.mapRectToScene(QRectF(0, 0, buttons.width(), buttons.height()))
    assert info.right() <= min(transport.left(), row.left()) + 1, (info, transport, row)
    assert max(transport.right(), row.right()) <= controls.left() + 1, (transport, row, controls)
    assert transport.right() <= controls.left() + 1, (transport, controls)
    objects["player"].setShowTrackInfo(False)


def test_features_switched_off_disappear_everywhere(qapp, app_window):
    """Settings → Features: a page that's off leaves the sidebar and Ctrl+K, can't be reached, and is left if
    it was showing; Home's cards and the lyrics button go too. Radio and podcasts start off."""
    window, objects, warnings = app_window
    shell = objects["shell"]
    assert shell.features["stations"] is False and shell.features["podcasts"] is False

    def invoke(method, *args):
        assert QMetaObject.invokeMethod(window, method, Qt.ConnectionType.DirectConnection,
                                        *[Q_ARG("QVariant", a) for a in args]), method
        for _ in range(3):
            qapp.processEvents()

    names = {"rail_stats": "Stats", "rail_recap": "Recap"}

    def rail_labels():
        return {names.get(n, n) for n in visible_names(window, "rail_")}

    palette = window.findChild(QObject, "commandPalette")

    def palette_titles():
        out = QMetaObject.invokeMethod(palette, "commands", Qt.ConnectionType.DirectConnection,
                                       Q_RETURN_ARG("QVariant"))
        return {c["t"] for c in plain(out)}

    turned_off = ("stats", "recap", "lyrics", "homeListening", "health")
    try:
        invoke("go", "stats")
        assert "Stats" in rail_labels() and "Stats" in palette_titles()
        for name in turned_off:
            shell.setFeature(name, False)
        for _ in range(3):
            qapp.processEvents()
        assert window.property("section") == "home", "the page being shown was switched off"
        assert not {"Stats", "Recap"} & rail_labels()
        assert not {"Stats", "Recap", "Lyrics", "Library health"} & palette_titles()
        invoke("go", "recap")
        assert window.property("section") == "home"
        assert "homeSection_listening" not in visible_names(window, "homeSection_")  # gone from Home, not just hidden
        assert not window.findChild(QObject, "homeHealthLink").property("visible")
        assert not window.findChild(QObject, "lyricsToggle").property("visible")
        invoke("go", "settings")
        check = find_item(window, "feature_stats")
        assert check is not None and check.property("checked") is False
    finally:
        for name in turned_off:
            shell.setFeature(name, True)
    for _ in range(3):
        qapp.processEvents()
    assert "Stats" in rail_labels()
    assert not warnings, warnings[:3]


def find_item(window, name):
    """An item by objectName anywhere in the window, Repeater rows included (they aren't QObject children).
    Looked up in QML: walking the item tree from Python leaves PySide wrappers behind."""
    found = QMetaObject.invokeMethod(window, "findItem", Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant"),
                                     Q_ARG("QVariant", name), Q_ARG("QVariant", None))
    return found if isinstance(found, QObject) else None


def visible_names(window, prefix):
    names = QMetaObject.invokeMethod(window, "visibleNames", Qt.ConnectionType.DirectConnection,
                                     Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", prefix), Q_ARG("QVariant", None))
    return set(plain(names) or [])


def test_internet_radio_page(qapp, app_window):
    """Switched on in Settings, Internet radio gets a sidebar entry and a page listing your stations, each with
    a menu; switched off, it's gone."""
    window, objects, warnings = app_window
    shell, stations = objects["shell"], objects["stations"]
    stations._db.add_station({"name": "Test FM", "url": "http://127.0.0.1:9/live", "tags": "ambient, chill",
                              "country": "Iceland", "codec": "MP3", "bitrate": 128})
    stations.refresh()

    def go(page):
        QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", page))
        for _ in range(3):
            qapp.processEvents()

    go("stations")
    assert window.property("section") == "home", "radio starts switched off"
    shell.setFeature("stations", True)
    try:
        go("stations")
        assert window.property("section") == "stations"
        saved = find_item(window, "savedStations")
        assert saved is not None and saved.property("height") > 40
        menu = window.findChild(QObject, "stationMenu") or find_item(window, "stationMenu")
        page = window.findChild(QObject, "pageStack").property("currentItem")
        QMetaObject.invokeMethod(page, "showMenu", Qt.ConnectionType.DirectConnection,
                                 Q_ARG("QVariant", {"id": 1, "name": "Test FM", "url": "http://x", "homepage": ""}))
        from conftest import wait_for

        assert menu is not None and wait_for(lambda: menu.property("opened"), timeout=2)
        QMetaObject.invokeMethod(menu, "close")
        add = window.findChild(QObject, "addStationDialog")
        QMetaObject.invokeMethod(add, "open")
        assert wait_for(lambda: add.property("opened"), timeout=2)
        assert add.property("linkOk") is False  # OK waits for a web link
        url = window.findChild(QObject, "stationUrl")
        url.setProperty("text", "  https://example.com/live  ")
        assert add.property("linkOk") is True
        url.setProperty("text", "file:///etc/passwd")
        assert add.property("linkOk") is False
        QMetaObject.invokeMethod(add, "close")
        assert not warnings, warnings[:3]
    finally:
        shell.setFeature("stations", False)
    for _ in range(3):
        qapp.processEvents()
    assert window.property("section") == "home"


def test_text_fields_use_the_themed_editing_menu(qapp, app_window):
    """Right-click in a text field opens the app's own menu; Qt's stock one is native and ignores the theme."""
    window, objects, warnings = app_window
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    for _ in range(3):
        qapp.processEvents()
    field = find_item(window, "settingsSearch")
    assert field.property("editMenuName") == "textEditMenu"
    del field
    assert not warnings, warnings[:3]


def test_podcast_pages(qapp, app_window):
    """Switched on, Podcasts lists your shows and new episodes; a show opens on its own page with its
    episodes and their menus, and Back returns."""
    from conftest import wait_for

    window, objects, warnings = app_window
    shell, podcasts = objects["shell"], objects["podcasts"]
    pid = podcasts._db.add_podcast({"title": "Test Talk", "author": "Host", "feed_url": "https://x/feed"})
    podcasts._db.merge_episodes(pid, [
        {"guid": "2", "title": "Episode Two", "url": "https://x/2.mp3", "published": 2_000_000_000, "duration": 1800},
        {"guid": "1", "title": "Episode One", "url": "https://x/1.mp3", "published": 1_900_000_000, "duration": 1200}])
    podcasts.reload()

    def invoke(method, *args):
        assert QMetaObject.invokeMethod(window, method, Qt.ConnectionType.DirectConnection,
                                        *[Q_ARG("QVariant", a) for a in args]), method
        for _ in range(3):
            qapp.processEvents()

    invoke("go", "podcasts")
    assert window.property("section") == "home", "podcasts start switched off"
    shell.setFeature("podcasts", True)
    try:
        invoke("go", "podcasts")
        assert window.property("section") == "podcasts"
        assert find_item(window, "followedShows").property("height") > 100
        assert find_item(window, "latestEpisodes").property("visible")
        invoke("openPodcast", pid)
        page = window.findChild(QObject, "pageStack").property("currentItem")
        assert page.property("podcastId") == pid
        assert wait_for(lambda: find_item(window, "episodeList").property("count") == 2)
        menu = page.findChild(QObject, "episodeMenu")
        QMetaObject.invokeMethod(menu, "showFor", Qt.ConnectionType.DirectConnection,
                                 Q_ARG("QVariant", podcasts.episodes._items[0]), Q_ARG("QVariant", False))
        assert wait_for(lambda: menu.property("opened"), timeout=2)
        QMetaObject.invokeMethod(menu, "close")
        for name in ("showSettings",):
            dialog = page.findChild(QObject, name)
            QMetaObject.invokeMethod(dialog, "open")
            assert wait_for(lambda: dialog.property("opened"), timeout=2)
            QMetaObject.invokeMethod(dialog, "close")
        notes = menu.findChild(QObject, "episodeNotesDialog")
        QMetaObject.invokeMethod(notes, "open")
        assert wait_for(lambda: notes.property("opened"), timeout=2)
        QMetaObject.invokeMethod(notes, "close")
        invoke("goBack")
        assert window.findChild(QObject, "pageStack").property("currentItem").objectName() == "podcasts"
        invoke("go", "settings")
        assert window.findChild(QObject, "settings_podcasts").property("visible")
        assert not warnings, warnings[:3]
    finally:
        shell.setFeature("podcasts", False)


def test_song_lists_work_from_the_keyboard(qapp, app_window):
    """Up and Down move between songs (not the volume), Enter plays, the Menu key opens the song's menu."""
    from conftest import wait_for
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    player = objects["player"]
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "songs"))
    for _ in range(4):
        qapp.processEvents()
    window.show()
    window.requestActivate()
    QTest.qWait(50)
    page = window.findChild(QObject, "pageStack").property("currentItem")
    first = find_item(window, "trackRow")
    assert first is not None
    QMetaObject.invokeMethod(first, "forceActiveFocus")
    start = first.property("rowIndex")
    volume = player.volume
    QTest.keyClick(window, Qt.Key.Key_Down)
    QTest.keyClick(window, Qt.Key.Key_Down)
    assert window.property("activeFocusItem").property("rowIndex") == start + 2
    assert player.volume == volume
    QTest.keyClick(window, Qt.Key.Key_Up)
    assert window.property("activeFocusItem").property("rowIndex") == start + 1
    QTest.keyClick(window, Qt.Key.Key_Menu)
    menu = window.findChild(QObject, "trackMenu")
    assert wait_for(lambda: menu.property("opened"), timeout=2)
    QMetaObject.invokeMethod(menu, "close")
    QTest.qWait(50)
    del page
    assert not warnings, warnings[:3]


def test_toast_undo_playlist_names_and_going_to_whats_playing(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    player, user_lib = objects["player"], objects["userLib"]

    def invoke(method, *args):
        QMetaObject.invokeMethod(window, method, Qt.ConnectionType.DirectConnection,
                                 *[Q_ARG("QVariant", a) for a in args])
        for _ in range(3):
            qapp.processEvents()

    # a toast with Undo: clearing the queue can be taken back from it
    toast = window.findChild(QObject, "toast")
    length = player.queueLength
    player.clearQueue()
    QMetaObject.invokeMethod(toast, "show", Q_ARG("QVariant", "Queue cleared"), Q_ARG("QVariant", 0),
                             Q_ARG("QVariant", "Undo"), Q_ARG("QVariant", None))
    assert player.queueLength == 0
    assert player.undoQueue() and player.queueLength == length

    # the open playlist's heading follows a rename made elsewhere
    pid = user_lib.playlists.get(0)["id"]
    invoke("openPlaylist", pid, user_lib.playlists.get(0)["name"])
    page = window.findChild(QObject, "pageStack").property("currentItem")
    user_lib.renamePlaylist(pid, "Late Evening")
    assert wait_for(lambda: page.property("playlistName") == "Late Evening")
    user_lib.renamePlaylist(pid, "Evening")

    # the playing bar's cover leads to what's playing: here a station, to the radio page
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtTest import QTest

    with listening_extras(objects):
        invoke("go", "home")
        stations = objects["stations"]
        player.playList([stations._entry(stations._db.stations()[0])], 0)
        title = find_item(window, "barCover")
        centre = title.mapToScene(QPointF(title.width() / 2, title.height() / 2))
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         QPoint(int(centre.x()), int(centre.y())))
        assert wait_for(lambda: window.property("section") == "stations")
        player.stop()
        player.clearQueue()
    del title
    assert not warnings, warnings[:3]


def test_search_finds_stations_and_shows_and_pages_remember_their_scroll(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    with listening_extras(objects):
        search = find_item(window, "searchField")
        search.setProperty("text", "Exceedingly")
        assert wait_for(lambda: window.findChild(QObject, "pageStack").property("currentItem").objectName() == "search")
        page = window.findChild(QObject, "pageStack").property("currentItem")
        assert wait_for(lambda: len(plain(page.property("stationHits"))) == 1)
        search.setProperty("text", "Quite Some Time")
        assert wait_for(lambda: len(plain(page.property("podcastHits"))["shows"]) == 1)
        search.setProperty("text", "")
    # scroll memory: back on a page, it's where it was
    window.resize(1100, 520)
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    for _ in range(4):
        qapp.processEvents()
    flick = QMetaObject.invokeMethod(window, "flickOf", Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant"),
                                     Q_ARG("QVariant", window.findChild(QObject, "pageStack").property("currentItem")),
                                     Q_ARG("QVariant", 0))
    flick.setProperty("contentY", 400)
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "home"))
    QMetaObject.invokeMethod(window, "goBack", Qt.ConnectionType.DirectConnection)

    def scrolled():
        f = QMetaObject.invokeMethod(window, "flickOf", Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant"),
                                     Q_ARG("QVariant", window.findChild(QObject, "pageStack").property("currentItem")),
                                     Q_ARG("QVariant", 0))
        return f is not None and abs(f.property("contentY") - 400) < 2
    assert wait_for(scrolled, timeout=3)
    window.resize(1100, 1600)
    assert not warnings, warnings[:3]


def test_whats_new_fits_a_short_window(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    shell = objects["shell"]
    old = shell._settings.value("ui/lastVersion", "")
    shell._settings.setValue("ui/lastVersion", "0.0.1")
    try:
        window.resize(900, 520)
        shell.whatsNewChanged.emit()
        dlg = window.findChild(QObject, "whatsNewDialog")
        QMetaObject.invokeMethod(dlg, "open")
        assert wait_for(lambda: dlg.property("opened"))
        assert dlg.property("height") <= window.height()
        QMetaObject.invokeMethod(dlg, "close")
        assert wait_for(lambda: shell.whatsNew == [])
    finally:
        shell._settings.setValue("ui/lastVersion", old)
        shell._whats_new_dismissed = False
    assert not [w for w in warnings if "main.qml" in w], warnings


def test_genres_found_online_are_reviewed_before_saving(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    library, editor = objects["library"], objects["metaEditor"]
    albums = [library.albums.get(i) for i in range(2)]
    editor._genres["proposals"] = [
        {"album_key": a["album_key"], "album": a["album"], "artist": a["album_artist"], "genre": g,
         "genres": [g, "Ambient"], "source": src, "songs": 2}
        for a, g, src in zip(albums, ("Shoegaze", "Folk"), ("album", "artist"))]
    editor.genresChanged.emit()
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "health"))
    assert wait_for(lambda: window.findChild(QObject, "genreReview") is not None)
    dlg = window.findChild(QObject, "genreReview")
    QMetaObject.invokeMethod(dlg, "open")
    assert wait_for(lambda: dlg.property("opened"))
    assert dlg.property("kept") == 1  # the artist's genre is a guess, so it starts unticked
    saved = []
    editor._run = lambda fn, items: saved.append(items)  # the seeded songs aren't real files to write to
    try:
        QMetaObject.invokeMethod(dlg, "accept")
        assert wait_for(lambda: saved)
    finally:
        del editor._run
    assert saved == [[(albums[0]["album_key"], "Shoegaze")]]
    assert plain(editor.genreProposals) == []
    assert not [w for w in warnings if "GenreReview" in w or "HealthPage" in w], warnings


def test_years_numbers_and_tags_found_are_reviewed_before_saving(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    library, editor = objects["library"], objects["metaEditor"]
    albums = [library.albums.get(i) for i in range(2)]
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "health"))
    assert wait_for(lambda: window.findChild(QObject, "fixReview") is not None)
    dlg = window.findChild(QObject, "fixReview")
    asked = []

    def fetch(kind, online):
        asked.append(kind)
        editor._fixes_progress.emit({"busy": False, "proposals": [], "finished": True})

    editor._fetch_fixes = fetch  # (no lookups here)
    try:
        # the Health page offers each check's "Find all" when it has something to fix
        assert wait_for(lambda: library.health.get("checks") is not None and not library.health["loading"])
        library._health = {"checks": [{"id": "year", "title": "Albums without a year", "detail": "", "kind": "album",
                                       "count": 2, "items": []}], "issues": 2, "score": 90}
        library.healthChanged.emit()
        assert wait_for(lambda: "findAll_year" in visible_names(window, "findAll_"))
        QMetaObject.invokeMethod(find_item(window, "findAll_year"), "clicked")
        assert wait_for(lambda: asked == ["year"] and not editor.fixesBusy)
    finally:
        del editor._fetch_fixes
    editor._fixes.update(kind="year", proposals=[
        {"kind": "year", "key": a["album_key"], "title": a["album"], "artist": a["album_artist"], "songs": 2,
         "year": y, "source": "names", "note": ""} for a, y in zip(albums, (1999, 2004))])
    editor.fixesChanged.emit()
    QMetaObject.invokeMethod(dlg, "open")
    assert wait_for(lambda: dlg.property("opened"))
    assert dlg.property("kept") == 2
    saved = []
    editor._run = lambda fn, items: saved.append(items)  # the seeded songs aren't real files to write to
    try:
        QMetaObject.invokeMethod(dlg, "accept")
        assert wait_for(lambda: saved)
    finally:
        del editor._run
    assert [(i["key"], i["year"]) for i in saved[0]] == [(albums[0]["album_key"], "1999"), (albums[1]["album_key"], "2004")]
    assert plain(editor.fixProposals) == []
    assert not [w for w in warnings if "FixReview" in w or "HealthPage" in w], warnings


def home_sections(window):
    order = [n for n in visible_names(window, "homeSection_")]
    # (visibleNames walks the tree; the Flow lays them out in the model's order, so sort by position)
    items = {n: find_item(window, n) for n in order}
    return [n[len("homeSection_"):] for n in sorted(order, key=lambda n: (items[n].property("y"), items[n].property("x")))]


def test_home_sections_follow_the_chosen_order_and_switches(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    shell = objects["shell"]
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "home"))
    assert wait_for(lambda: home_sections(window)[:3] == ["random", "listening", "facts"])
    shown = home_sections(window)
    assert "jumpBackIn" in shown and "recent" in shown
    assert "rediscover" not in shown  # off unless chosen
    try:
        # a section's menu moves it past the next one shown, and hides it (with an Undo)
        stack = window.findChild(QObject, "pageStack")
        wait_for(lambda: False, timeout=0.5)  # (the page it replaces goes first)
        assert wait_for(lambda: not stack.property("busy"))
        page = stack.property("currentItem")
        QMetaObject.invokeMethod(page, "sectionMenu", Q_ARG("QVariant", "jumpBackIn"))
        up = page.findChild(QObject, "homeSectionUp")
        assert wait_for(lambda: up.property("enabled"))
        up.triggered.emit()
        up = page = None  # (a wrapper kept past the page's life would be handed back for a later item at its address)
        assert wait_for(lambda: home_sections(window).index("jumpBackIn") < home_sections(window).index("facts"))
        QMetaObject.invokeMethod(stack.property("currentItem"), "hide", Q_ARG("QVariant", "facts"))
        assert wait_for(lambda: "facts" not in home_sections(window))
        assert shell.features["homeFacts"] is False
        # switched back on in Settings → Features → Home, and Rediscover chosen too
        shell.setFeature("homeFacts", True)
        shell.setFeature("homeRediscover", True)
        assert wait_for(lambda: "facts" in home_sections(window))
        if objects["userLib"].rediscover.count:
            assert wait_for(lambda: "rediscover" in home_sections(window))
        # the random album and the listening card side by side only while they're next to each other
        shell.resetHomeOrder()
        window.resize(1280, 800)
        assert wait_for(lambda: home_sections(window)[:2] == ["random", "listening"])
        # beside it, once the resize has been laid out (the width read again each time: on a slow machine the
        # random album can still be full width the first time it's looked at)
        assert wait_for(lambda: find_item(window, "homeSection_listening").property("x")
                        > find_item(window, "homeSection_random").property("width"))
        width = find_item(window, "homeSection_random").property("width")
        shell.moveHomeSection("listening", 1)
        assert wait_for(lambda: home_sections(window)[:3] == ["random", "facts", "listening"])
        assert wait_for(lambda: find_item(window, "homeSection_random").property("width") > 2 * width - 50)  # alone: full width
    finally:
        shell.resetHomeOrder()
        shell.setFeature("homeFacts", True)
        shell.setFeature("homeRediscover", False)
    assert not [w for w in warnings if "HomePage" in w or "MosaicCard" in w], warnings


def test_customize_home_opens_its_list_in_settings(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    shell = objects["shell"]
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "home"))
    stack = window.findChild(QObject, "pageStack")
    wait_for(lambda: False, timeout=0.5)  # (the page it replaces goes first)
    assert wait_for(lambda: stack.property("currentItem").objectName() == "home" and not stack.property("busy"))
    QMetaObject.invokeMethod(stack.property("currentItem"), "customize")
    assert wait_for(lambda: "homeOrder_random" in visible_names(window, "homeOrder_"))
    assert sorted(visible_names(window, "homeOrder_")) == sorted("homeOrder_" + s for s in shell.homeOrder)
    QMetaObject.invokeMethod(find_item(window, "homeOrderDown_random"), "clicked")
    assert wait_for(lambda: shell.homeOrder[:2] == ["listening", "random"])
    shell.resetHomeOrder()
    assert not [w for w in warnings if "SettingsPage" in w], warnings


FEATURE_LABELS = {"liked": "Liked Songs", "folders": "Folders", "stats": "Stats", "history": "History",
                  "recap": "Recap", "visualizer": "Visualizer", "health": "Library health", "lyrics": "Lyrics",
                  "stations": "Internet radio", "podcasts": "Podcasts"}
# Words that only describe something (Settings' notes about offline mode or backups), not a way into the feature.
FEATURE_PROSE = ("folders that can't be found", "folders are scanned", "import history", "import listening history",
                 "no lyrics, cover, genre or bio lookups", "watch the folders", "playlists, history, stations", "music's stats")


def visible_texts(window):
    texts = QMetaObject.invokeMethod(window, "visibleTexts", Qt.ConnectionType.DirectConnection,
                                     Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", None))
    return plain(texts) or []


def test_a_switched_off_feature_is_gone_from_every_page(qapp, app_window):
    """Settings → Features promises a switched-off feature "disappears everywhere": no page, link, button or
    heading names it any more."""
    window, objects, warnings = app_window
    shell = objects["shell"]
    pages = ["home", "albums", "artists", "songs", "settings", *FEATURE_LABELS]
    with listening_extras(objects):
        leaks = []
        for feature, label in FEATURE_LABELS.items():
            shell.setFeature(feature, False)
            try:
                for page in pages:
                    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", page))
                    for _ in range(20):
                        qapp.processEvents()
                    leaks += [(feature, page, t[:80]) for t in visible_texts(window)
                              if label.lower() in t.lower() and not any(p in t.lower() for p in FEATURE_PROSE)]
            finally:
                shell.setFeature(feature, True)
    assert leaks == []
    assert not [w for w in warnings if "main.qml" in w], warnings


def test_sidebar_entries_are_dragged_into_a_new_order(qapp, app_window):
    from conftest import wait_for
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    shell = objects["shell"]
    try:
        songs, home = find_item(window, "rail_songs"), find_item(window, "rail_home")
        start = songs.mapToScene(songs.boundingRect().center())
        end = home.mapToScene(home.boundingRect().center())
        x, y0, y1 = int(start.x()), int(start.y()), int(end.y())
        QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(x, y0))
        for i in range(1, 13):
            QTest.mouseMove(window, QPoint(x, y0 + (y1 - y0) * i // 12), 10)
        QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(x, y1), 10)
        assert wait_for(lambda: shell.sidebarOrder[0] == "songs")
        assert wait_for(lambda: find_item(window, "rail_songs").mapToScene(QPointF(0, 0)).y()
                        < find_item(window, "rail_home").mapToScene(QPointF(0, 0)).y())
        # and the same order is listed in Settings, where it can be reset
        QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "settings"))
        assert wait_for(lambda: find_item(window, "sidebarOrder_songs") is not None)
        find_item(window, "resetSidebarOrder").clicked.emit()
        assert wait_for(lambda: shell.sidebarOrder[0] == "home")
    finally:
        shell.resetSidebarOrder()
    assert not [w for w in warnings if "Sidebar" in w or "SettingsPage" in w], warnings


def test_music_servers_section_and_its_add_dialog(qapp, app_window):
    """Switched on, Settings gets a Music servers section; adding one warns about a link that isn't secure."""
    window, objects, warnings = app_window
    shell = objects["shell"]
    from conftest import wait_for

    def go(page):
        QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", page))
        for _ in range(3):
            qapp.processEvents()

    go("settings")
    assert "settings_servers" not in visible_names(window, "settings_servers")  # off to begin with
    shell.setFeature("servers", True)
    try:
        for _ in range(3):
            qapp.processEvents()
        assert visible_names(window, "settings_servers") and find_item(window, "addServer") is not None
        dlg = window.findChild(QObject, "addServerDialog")
        QMetaObject.invokeMethod(dlg, "open")
        assert wait_for(lambda: dlg.property("opened"), timeout=2)
        assert dlg.property("ready") is False  # OK waits for a link, a user name and a password
        window.findChild(QObject, "serverLink").setProperty("text", "http://music.example.com")
        window.findChild(QObject, "serverUser").setProperty("text", "me")
        window.findChild(QObject, "serverPassword").setProperty("text", "pw")
        assert dlg.property("ready") is True
        assert objects["servers"].linkIsSecure("http://music.example.com") is False
        assert objects["servers"].linkIsSecure("http://192.168.1.4:4533") is True
        QMetaObject.invokeMethod(dlg, "close")
        assert not [w for w in warnings if "SettingsPage" in w or "main.qml" in w], warnings[:3]
    finally:
        shell.setFeature("servers", False)


def test_a_genre_opens_from_an_album_and_lists_what_carries_it(qapp, app_window):
    """A genre's page lists its albums and artists and plays them all."""
    from conftest import wait_for

    window, objects, warnings = app_window
    library = objects["library"]
    assert QMetaObject.invokeMethod(window, "openGenre", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "dream pop"))
    assert wait_for(lambda: window.findChild(QObject, "genreTitle") is not None)
    assert window.findChild(QObject, "genreTitle").property("text") == "Dream Pop"  # as the tags spell it
    info = plain(library.genrePage("dream pop"))
    assert info["albums"] == 2 and info["tracks"] == 8 and {a["album"] for a in info["albumList"]} == {"Northern Lights", "Tidal"}
    played = []
    library._play = lambda tracks, index=0: played.append((len(tracks), index))  # the seeded songs aren't real files
    try:
        library.playGenre("Dream Pop", False)
    finally:
        del library._play
    assert played == [(8, 0)]
    names = [g["name"] for g in plain(library.genreList)]
    assert names[0] == "Dream Pop"
    assert not [w for w in warnings if "Genre" in w], warnings


def test_songs_sort_by_genre(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    library = objects["library"]
    library.setSongSort("genre")
    try:
        assert wait_for(lambda: library.sortedSongs.count == library.songs.count > 0)
        rows = library.sortedSongs.toList()
        assert [r["genre"] for r in rows] == sorted((r["genre"] for r in rows), key=lambda g: (not g, g.casefold()))
        library.setSongSort("artist")
        rows = library.sortedSongs.toList()
        assert [r["artist"].casefold() for r in rows] == sorted(r["artist"].casefold() for r in rows)
    finally:
        library.setSongSort("title")


def test_the_new_playlist_name_fits_its_dialog(qapp, app_window):
    """The name field was 280 wide in a dialog sized from its (narrower) implicit width, so it stuck out."""
    window, _objects, _warnings = app_window
    dialog = window.findChild(QObject, "createPlaylistDialog")
    QMetaObject.invokeMethod(dialog, "open")
    for _ in range(5):
        qapp.processEvents()
    field = window.findChild(QObject, "createPlaylistName")
    assert field.property("width") >= 200
    assert field.property("width") <= dialog.property("availableWidth") + 0.5
    QMetaObject.invokeMethod(dialog, "close")


def test_explicit_and_hi_res_badges_show_and_switch_off(qapp, app_window):
    from conftest import wait_for

    window, objects, warnings = app_window
    shell = objects["shell"]
    QMetaObject.invokeMethod(window, "openAlbum", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "k0"))

    def shown(name):
        stack, found = [window.contentItem()], []
        while stack:
            item = stack.pop()
            if item.objectName() == name and item.isVisible():
                found.append(item)
            stack.extend(item.childItems())
        return found

    try:
        # the one 24-bit explicit song: an E and a Hi-Res badge on its row
        assert wait_for(lambda: len(shown("explicitBadge")) == 1 and len(shown("hiResBadge")) == 1)
        assert not shown("cleanBadge")  # a C for the clean one only when asked for
        shell.setSongBadge("cleanBadges", True)
        assert wait_for(lambda: len(shown("cleanBadge")) == 1)
        shell.setSongBadge("cleanBadges", False)
        shell.setSongBadge("bitDepth", True)  # every song's depth: the other three 16-bit songs say so too
        assert wait_for(lambda: len(shown("hiResBadge")) == 4)
        # the Hi-Res badge as a gold M (issue 82): an M on the hi-res song, and every song keeps its depth pill
        shell.setSongBadge("masterBadge", True)
        assert wait_for(lambda: len(shown("masterBadge")) == 1 and len(shown("hiResBadge")) == 4)
        shell.setSongBadge("bitDepth", False)
        assert wait_for(lambda: len(shown("masterBadge")) == 1 and not shown("hiResBadge"))
        shell.setSongBadge("masterBadge", False)
        shell.setSongBadge("explicitBadges", False)
        shell.setSongBadge("hiResBadges", False)
        assert wait_for(lambda: not shown("explicitBadge") and not shown("hiResBadge"))
        assert not warnings, warnings[:3]
    finally:
        shell.setSongBadge("explicitBadges", True)
        shell.setSongBadge("hiResBadges", True)


def test_volume_icon_scrolls_mutes_and_opens_a_slider(qapp, app_window):
    """The wheel over the volume icon turns it up and down, a middle click mutes, and in Now Playing a click
    opens a slider above the icon."""
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    player = objects["player"]
    player.setVolume(0.5)
    if player.muted:
        player.toggleMute()

    def centre(item):
        p = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        return QPoint(int(p.x()), int(p.y()))

    def settle():
        for _ in range(4):
            qapp.processEvents()

    def wheel(item, notches):
        pos = QPointF(centre(item))
        qapp.sendEvent(window, QWheelEvent(pos, pos, QPoint(0, 0), QPoint(0, 120 * notches), Qt.MouseButton.NoButton,
                                           Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
        settle()

    bar_volume = window.findChild(QObject, "muteButton")
    wheel(bar_volume, 2)
    assert abs(player.volume - 0.6) < 0.001
    wheel(bar_volume, -4)
    assert abs(player.volume - 0.4) < 0.001
    QTest.mouseClick(window, Qt.MouseButton.MiddleButton, Qt.KeyboardModifier.NoModifier, centre(bar_volume))
    settle()
    assert player.muted
    QTest.mouseClick(window, Qt.MouseButton.MiddleButton, Qt.KeyboardModifier.NoModifier, centre(bar_volume))
    settle()
    assert not player.muted

    now_playing = window.findChild(QObject, "nowPlayingView")
    now_playing.setProperty("open", True)
    settle()
    from conftest import wait_for

    np_volume = window.findChild(QObject, "nowPlayingVolume")
    assert wait_for(lambda: np_volume.isVisible() and np_volume.mapToScene(QPointF(0, 0)).y() > 0)
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, centre(np_volume))
    settle()
    assert np_volume.property("popupOpen")
    popup = next((o for o in window.findChildren(QObject, "volumePopupSlider") if o.isVisible()), None)
    assert popup is not None and abs(popup.property("value") - 0.4) < 0.001
    assert popup.mapToScene(QPointF(0, popup.height())).y() < np_volume.mapToScene(QPointF(0, 0)).y()  # above it
    wheel(np_volume, 1)
    assert abs(player.volume - 0.45) < 0.001
    now_playing.setProperty("open", False)
    settle()
    assert not warnings, warnings[:3]


def test_built_in_title_bar_and_going_back_to_the_systems(qapp, app_window):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    shell = objects["shell"]

    def settle():
        for _ in range(4):
            qapp.processEvents()

    def click(name):
        item = window.findChild(QObject, name)
        p = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(int(p.x()), int(p.y())))
        settle()

    shell.setCustomTitleBar(True)
    shell.setTitleBarMinimize(True)
    settle()
    try:
        assert window.flags() & Qt.WindowType.FramelessWindowHint
        controls = window.findChild(QObject, "windowControls")
        assert controls.isVisible() and window.findChild(QObject, "windowMinimize").isVisible()
        shell.setTitleBarMinimize(False)  # the minimize button can go; maximize and close stay
        settle()
        assert not window.findChild(QObject, "windowMinimize").isVisible()
        assert window.findChild(QObject, "windowMaximize").isVisible() and window.findChild(QObject, "windowClose").isVisible()
        # the search field leaves room for the buttons
        search = window.findChild(QObject, "searchField")
        assert search.mapToScene(QPointF(search.width(), 0)).x() < controls.mapToScene(QPointF(0, 0)).x()
        # on the left: before the search, close first
        shell.setTitleBarSide("left")
        settle()
        assert controls.mapToScene(QPointF(controls.width(), 0)).x() < search.mapToScene(QPointF(0, 0)).x()
        close, maxi = window.findChild(QObject, "windowClose"), window.findChild(QObject, "windowMaximize")
        assert close.mapToScene(QPointF(0, 0)).x() < maxi.mapToScene(QPointF(0, 0)).x()
        shell.setTitleBarSide("right")
        settle()
        # close does what closing the window does: with "Ask every time", it asks. (QML read handleClose's
        # answer as True, not "ask", while it had a second slot signature returning bool: closing did nothing.)
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtQml import QQmlEngine, QQmlExpression

        shell.setCloseAction("ask")
        context = QQmlEngine.contextForObject(window)
        answer, failed = QQmlExpression(context, window, "shell.handleClose()").evaluate()
        assert not failed and answer == "ask"
        if QGuiApplication.platformName() != "offscreen":  # offscreen windows get no close events at all
            click("windowClose")
            dialog = window.findChild(QObject, "closeDialog")
            assert dialog.property("opened") or dialog.property("visible")
            QMetaObject.invokeMethod(dialog, "close")
            settle()

        shell.setCustomTitleBar(False)  # back to the system's title bar
        settle()
        assert not window.flags() & Qt.WindowType.FramelessWindowHint
        assert not controls.isVisible()
        assert not warnings, warnings[:3]
    finally:
        shell.setCustomTitleBar(True)
        shell.setTitleBarMinimize(True)


def test_a_page_at_the_top_stays_there_when_the_window_is_resized(qapp, app_window):
    """Narrowing the window wraps the album's notes and makes its header taller; the list kept its scroll
    position, so the page ended up part way down with the cover cut off. A page you scrolled keeps its place."""

    window, objects, warnings = app_window
    window.resize(1280, 700)

    def settle():  # until the page's layout stops moving (a busy machine takes several passes)
        last = None
        for _ in range(60):
            for _ in range(4):
                qapp.processEvents()
            now = (lst.property("originY"), lst.property("contentY")) if lst is not None else None
            if now is not None and now == last:
                return
            last = now

    lst = None
    QMetaObject.invokeMethod(window, "openAlbum", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "k0"))
    for _ in range(8):
        qapp.processEvents()
    page = window.findChild(QObject, "pageStack").property("currentItem")
    items = [page]
    while items and lst is None:
        item = items.pop()
        lst = item if "ListView" in item.metaObject().className() else None
        items.extend(item.childItems())

    def gap():
        return lst.property("contentY") - lst.property("originY")

    settle()

    for width in (700, 1280, 760, 1280):
        window.resize(width, 700)
        settle()
        assert abs(gap()) < 1, (width, gap())
    window.resize(700, 700)  # narrow: a smaller cover, a shorter header
    settle()
    lst.setProperty("contentY", lst.property("originY") + 40)  # scrolled a little
    settle()
    window.resize(1280, 700)  # the header grows again
    settle()
    # still scrolled, not snapped back to the top (how far exactly depends on how Qt clamps a page this short
    # while it lays out again, so only "not at the top" is certain)
    assert gap() > 1
    assert not warnings, warnings[:3]


@pytest.mark.parametrize("width", [1280, 900])
def test_every_queue_button_is_inside_the_panel(qapp, app_window, width):
    """Export and Save were pushed off the left of the queue panel by the buttons after them."""
    from PySide6.QtCore import QRectF

    window, objects, warnings = app_window
    window.resize(width, 800)
    window.setProperty("queueOpen", True)
    for _ in range(8):
        qapp.processEvents()
    actions = window.findChild(QObject, "queueActions")
    panel = actions.parentItem()
    box = panel.mapRectToScene(QRectF(0, 0, panel.width(), panel.height()))
    shown = [b for b in actions.childItems() if b.isVisible()]
    assert len(shown) >= 3
    for b in shown:
        r = b.mapRectToScene(QRectF(0, 0, b.width(), b.height()))
        assert box.contains(r), (b.property("text"), r, box)
    window.setProperty("queueOpen", False)
    assert not warnings, warnings[:3]


def test_the_mouse_wheel_scrolls_evenly_adds_up_and_takes_hi_res_steps(qapp, app_window):
    """Qt's own wheel handling moved Settings 72 px a notch, three quick notches only 99 px, and a high-resolution
    wheel (a notch sent as eight steps of 15) 31 px. Every notch now goes the same way, whichever wheel."""
    import time

    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent

    window, objects, warnings = app_window
    shell = objects["shell"]
    window.resize(1280, 800)

    def settle(ms):
        end = time.monotonic() + ms / 1000
        while time.monotonic() < end:
            qapp.processEvents()
            time.sleep(0.005)

    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    settle(300)
    page = window.findChild(QObject, "pageStack").property("currentItem")
    items, view = [page], None
    while items and view is None:
        item = items.pop()
        name = item.metaObject().className()
        if ("Flickable" in name or "ListView" in name) and item.property("contentHeight") > item.height():
            view = item
        items.extend(item.childItems())
    clock, pos = [10_000], QPointF(700, 400)

    def scroll(steps):
        view.setProperty("contentY", view.property("originY"))
        settle(100)
        start = view.property("contentY")
        for angle in steps:
            clock[0] += 16
            e = QWheelEvent(pos, pos, QPoint(0, 0), QPoint(0, -angle), Qt.MouseButton.NoButton,
                            Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
            e.setTimestamp(clock[0])
            qapp.sendEvent(window, e)
            settle(16)
        settle(400)
        return view.property("contentY") - start

    one = scroll([120])
    assert 100 <= one <= 120  # a notch: about three lines
    assert abs(scroll([120] * 3) - 3 * one) < 2  # quick notches add up
    assert abs(scroll([15] * 8) - one) < 2  # a high-resolution wheel's notch goes as far as any other
    shell.setScrollSpeed(2.0)
    try:
        assert abs(scroll([120]) - 2 * one) < 2
    finally:
        shell.setScrollSpeed(1.0)
    assert not warnings, warnings[:3]


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
def test_the_wheel_over_a_shelf_moves_the_page_or_the_shelf(qapp, app_window):
    """Issues 105 and 109: the wheel over Home's shelves moves the albums when the turn starts over the shelf,
    while a page scroll already under way carries on past it; Shift+wheel always moves them; the setting can
    always move the row, or leave the wheel to the page."""
    import time

    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QWheelEvent

    window, objects, warnings = app_window
    shell = objects["shell"]
    window.resize(900, 800)

    def settle(ms):
        end = time.monotonic() + ms / 1000
        while time.monotonic() < end:
            qapp.processEvents()
            time.sleep(0.005)

    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "home"))
    settle(400)
    page = window.findChild(QObject, "pageStack").property("currentItem")
    items, shelf = [page], None
    while items and shelf is None:
        item = items.pop()
        if ("ListView" in item.metaObject().className() and item.isVisible()  # one that scrolls sideways
                and item.property("contentWidth") > item.width() + 50 and item.property("contentHeight") <= item.height() + 1):
            shelf = item
        items.extend(item.childItems())
    assert shelf is not None
    # Issue 110: room above the covers for the hover lift (a sideways list's cards sat at its clipped top)
    first = next(c for c in shelf.property("contentItem").childItems() if c.objectName() == "albumCard")
    assert first.mapToScene(QPointF(0, 0)).y() - shelf.mapToScene(QPointF(0, 0)).y() >= 12
    from hallucinate.thumbs import ArtProvider

    assert ArtProvider.parse("128~2/file:///a.jpg") == (128, "/a.jpg")  # a Cover's retry asks for the same picture
    flick = shelf.parentItem()
    while flick is not None and flick.property("contentY") is None:
        flick = flick.parentItem()
    while shelf.mapToScene(QPointF(0, shelf.height())).y() > window.height() - 120:  # bring it into view
        flick.setProperty("contentY", flick.property("contentY") + 100)
        settle(20)
    clock = [50_000]

    def send(pos, angle, mods=Qt.KeyboardModifier.NoModifier):
        clock[0] += 500
        e = QWheelEvent(pos, pos, QPoint(0, 0), QPoint(0, angle), Qt.MouseButton.NoButton, mods,
                        Qt.ScrollPhase.NoScrollPhase, False)
        e.setTimestamp(clock[0])
        qapp.sendEvent(window, e)

    def wheel(angle, mods=Qt.KeyboardModifier.NoModifier, page_first=False):
        shelf.setProperty("contentX", shelf.property("originX") - shelf.property("leftMargin"))
        settle(800)  # (any earlier page scroll is over)
        start = shelf.property("contentX")
        if page_first:  # the page is being scrolled, and the pointer reaches the shelf on the way
            send(QPointF(window.width() - 40, 120), angle)
            settle(30)
        send(shelf.mapToScene(QPointF(shelf.width() / 2, shelf.height() / 2)), angle, mods)
        settle(400)
        return shelf.property("contentX") - start

    assert wheel(-120) > 100  # a turn that starts over the shelf moves it
    assert wheel(-120, page_first=True) == 0  # a page scroll carries on past it
    assert wheel(-120, Qt.KeyboardModifier.ShiftModifier, page_first=True) > 100
    try:
        shell.setUiValue("shelfWheel", "page")
        assert wheel(-120) == 0
        assert wheel(-120, Qt.KeyboardModifier.ShiftModifier) > 100
        shell.setUiValue("shelfWheel", "row")
        assert wheel(-120, page_first=True) > 100
    finally:
        shell.setUiValue("shelfWheel", "auto")

    # Issue 109: a mouse drag along a shelf moves it, as before selecting by dragging came in; it selects nothing
    from PySide6.QtCore import QPoint as P
    from PySide6.QtTest import QTest

    shelf.setProperty("contentX", shelf.property("originX") - shelf.property("leftMargin"))
    settle(100)
    start = shelf.property("contentX")
    c = shelf.mapToScene(QPointF(shelf.width() * 0.8, shelf.height() * 0.4))
    a = P(int(c.x()), int(c.y()))
    QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
    for k in range(1, 13):
        QTest.mouseMove(window, P(a.x() - 25 * k, a.y()))
        qapp.processEvents()
        time.sleep(0.01)
    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, P(a.x() - 300, a.y()))
    settle(300)
    assert shelf.property("contentX") - start > 100
    assert _js(window, "Selection.count") == 0
    assert not warnings, warnings[:3]


def test_adding_to_a_playlist_from_the_song_album_and_collection_menus(qapp, app_window):
    """Issue 92: the playlist items of a submenu are MenuItems, whose own `menu` (the submenu) hid the menu's id
    of the same name: "Add to playlist" failed with "incompatible arguments" and added nothing."""
    from conftest import wait_for
    from PySide6.QtQml import QQmlEngine, QQmlExpression

    window, objects, warnings = app_window
    user_lib = objects["userLib"]
    pid = user_lib.createPlaylist("Mine")
    assert wait_for(lambda: any(user_lib.playlists.get(i)["id"] == pid for i in range(user_lib.playlists.rowCount())))
    path = objects["library"].albumPaths(["k0"])[0]

    def pick(menu, name):
        sub = menu.findChild(QObject, "addToPlaylistMenu")
        ctx = QQmlEngine.contextForObject(sub)
        script = ("(function () { for (var i = 0; i < count; i++) { var it = itemAt(i);"
                  " if (it && it.text === '%s') it.triggered() } })()" % name)
        QQmlExpression(ctx, sub, script).evaluate()

    def count():
        user_lib.openPlaylist(pid)
        for _ in range(20):
            qapp.processEvents()
        return user_lib.playlistTracks.rowCount()

    song_menu = window.findChild(QObject, "trackMenu")
    QMetaObject.invokeMethod(song_menu, "show", Q_ARG("QVariant", path), Q_ARG("QVariant", "T"),
                             Q_ARG("QVariant", "songs"), Q_ARG("QVariant", 0))
    pick(song_menu, "Mine")
    assert wait_for(lambda: count() == 1), "the song menu added nothing"
    QMetaObject.invokeMethod(song_menu, "close")

    album_menu = window.findChild(QObject, "albumMenu")
    QMetaObject.invokeMethod(album_menu, "show", Q_ARG("QVariant", ["k0"]), Q_ARG("QVariant", "A"), Q_ARG("QVariant", ""))
    pick(album_menu, "Mine")
    assert wait_for(lambda: count() > 1), "the album menu added nothing"
    QMetaObject.invokeMethod(album_menu, "close")
    assert not [w for w in warnings if "incompatible arguments" in w], warnings


def test_now_playing_adds_its_song_to_a_playlist(qapp, app_window, tmp_path):
    """Issue 94: the player bar's ⋯ menu has Add to playlist, for the song that's playing."""
    from conftest import wait_for
    from PySide6.QtQml import QQmlEngine, QQmlExpression

    window, objects, warnings = app_window
    user_lib, player = objects["userLib"], objects["player"]
    pid = user_lib.createPlaylist("Road")
    from audio import encode

    song = encode(tmp_path / "np.flac", "flac", seconds=3, title="Np")
    player.playList([{"id": 99, "path": str(song), "title": "Np", "artist": "A", "album": "B", "duration": 3}], 0)
    assert wait_for(lambda: player.hasTrack)
    sub = window.findChild(QObject, "nowPlayingPlaylistMenu")
    assert sub is not None and sub.property("enabled")
    assert wait_for(lambda: any(user_lib.playlists.get(i)["name"] == "Road" for i in range(user_lib.playlists.rowCount())))
    QQmlExpression(QQmlEngine.contextForObject(sub), sub, "(function () { for (var i = 0; i < count; i++) {"
                   " var it = itemAt(i); if (it && it.text === 'Road') it.triggered() } })()").evaluate()

    import sqlite3

    def stored():
        with sqlite3.connect(str(tmp_path / "library.db")) as db:
            return [r[0] for r in db.execute("SELECT path FROM playlist_items WHERE playlist_id=?", (pid,))]
    assert wait_for(lambda: stored() == [str(song)])
    player.stop()
    assert not [w for w in warnings if "PlaybackMenu" in w or "incompatible" in w], warnings


def test_the_genres_page_lists_every_genre_and_a_genre_s_songs(qapp, app_window):
    """Issue 88: a Genres page in the sidebar. A tag naming several genres ("Pop; Indie") counts for each, and
    picking a genre lists every song that names it."""
    from conftest import wait_for

    window, objects, warnings = app_window
    library = objects["library"]
    db = library._db
    paths = [t["path"] for t in library.allTracks()]
    db.conn.execute("UPDATE tracks SET genre='Dream Pop; Shoegaze', s_genre='dream pop; shoegaze' WHERE path=?",
                    (paths[0],))
    db.conn.execute("UPDATE tracks SET genre='Shoegaze', s_genre='shoegaze' WHERE path=?", (paths[1],))
    db.commit()
    library.reload()
    assert wait_for(lambda: any(library.genresAz.get(i)["name"] == "Shoegaze" for i in range(library.genresAz.count)))
    names = [library.genresAz.get(i)["name"] for i in range(library.genresAz.count)]
    assert names == sorted(names, key=str.lower) and "Dream Pop" in names  # A–Z, each genre of the tag its own
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "genres"))
    for _ in range(20):
        qapp.processEvents()
    page = window.findChild(QObject, "pageStack").property("currentItem")
    assert page.objectName() == "genres"
    QMetaObject.invokeMethod(page, "pick", Q_ARG("QVariant", "Shoegaze"))
    for _ in range(20):
        qapp.processEvents()
    songs = window.findChild(QObject, "genresSongs")
    assert wait_for(lambda: songs.property("count") == 2)  # the song tagged with two genres too
    page.setProperty("songSort", "title")
    assert wait_for(lambda: songs.property("count") == 2)
    page.setProperty("order", "songs")
    assert window.findChild(QObject, "genresList").property("count") == library.genreModel.count
    assert not [w for w in warnings if "GenresPage" in w], warnings


def test_the_spectrum_analyzer_opens_from_a_song_s_menu(qapp, app_window, tmp_path):
    """Issue 96: a song's menu (and the player's ⋯ menu) opens the spectrum analyzer window."""
    from conftest import wait_for

    window, objects, warnings = app_window
    spectrograms = objects["spectrograms"]
    menu = window.findChild(QObject, "trackMenu")
    item = menu.findChild(QObject, "trackSpectrum")
    assert item is not None and window.findChild(QObject, "nowPlayingSpectrum") is not None
    path = objects["library"].allTracks()[0]["path"]
    QMetaObject.invokeMethod(menu, "show", Q_ARG("QVariant", path), Q_ARG("QVariant", "T"),
                             Q_ARG("QVariant", "songs"), Q_ARG("QVariant", 0))
    qapp.processEvents()
    item.triggered.emit()
    qapp.processEvents()
    spectrum = [w for w in qapp.topLevelWindows() if w.objectName() == "spectrumWindow"]
    assert spectrum and spectrum[0].isVisible()
    assert wait_for(lambda: not spectrograms.busy, timeout=60)  # (the seeded files aren't real audio: it says so)
    assert spectrograms.error or spectrograms.imageUrl
    spectrum[0].close()
    QMetaObject.invokeMethod(menu, "close")
    assert not [w for w in warnings if "Spectrum" in w], warnings


# --- selecting (Selection.qml, Pick, PickDrag) ---------------------------------------------------------------------
def _js(window, expr):
    from PySide6.QtQml import QQmlEngine, QQmlExpression

    out = QQmlExpression(QQmlEngine.contextForObject(window), window, expr).evaluate()
    return plain(out[0] if isinstance(out, tuple) else out)


def _visible(window, name):
    found, stack = [], [window.contentItem()]
    while stack:
        item = stack.pop()
        if not item.isVisible():
            continue
        if item.objectName() == name and item.width() > 0:
            found.append(item)
        stack.extend(item.childItems())
    return sorted(found, key=lambda i: (_at(i).y(), _at(i).x()))


def _at(item):
    """An item's top left corner in the window."""
    from PySide6.QtCore import QPointF

    return item.mapToScene(QPointF(0, 0))


def _click(window, item, mods=Qt.KeyboardModifier.NoModifier, button=Qt.MouseButton.LeftButton, dx=None):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    c = item.mapToScene(item.boundingRect().center())
    QTest.mouseClick(window, button, mods, QPoint(int(c.x() if dx is None else _at(item).x() + dx), int(c.y())))


def test_ctrl_click_adds_to_the_selection_on_an_artists_page(qapp, app_window):
    """The tester's report: on an artist's page, Ctrl+clicking a second song started the selection over, because
    the list ("Songs to start with") was a new array each time it was read."""
    from conftest import wait_for

    window, objects, warnings = app_window
    QMetaObject.invokeMethod(window, "openArtist", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "Aurora Vale"))
    assert wait_for(lambda: len(_visible(window, "trackRow")) >= 3)
    rows = _visible(window, "trackRow")
    for row in rows[:3]:
        _click(window, row, Qt.KeyboardModifier.ControlModifier, dx=140)
    assert wait_for(lambda: _js(window, "Selection.count") == 3)
    assert [r.property("selected") for r in rows[:3]] == [True, True, True]
    _click(window, rows[1], Qt.KeyboardModifier.ControlModifier, dx=140)  # and out again
    assert _js(window, "Selection.count") == 2 and not rows[1].property("selected")
    assert not warnings, warnings[:3]


def test_a_selection_lasts_across_pages_and_mixes_kinds(qapp, app_window):
    """Gathering from several pages: an album on Albums, then a song on Songs; the bar counts both, and acts on the
    album's songs and the song, once each. Esc clears it, with Undo."""
    from conftest import wait_for
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    go = lambda page: QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", page))  # noqa: E731
    go("albums")
    assert wait_for(lambda: len(_visible(window, "albumCard")) == 2)
    _click(window, _visible(window, "albumCard")[0], Qt.KeyboardModifier.ControlModifier)
    go("songs")
    assert wait_for(lambda: len(_visible(window, "trackRow")) == 8)
    songs = _visible(window, "trackRow")
    blue = next(r for r in songs if r.property("artist") == "Blue Harbor")
    aurora = next(r for r in songs if r.property("artist") == "Aurora Vale")
    _click(window, blue, Qt.KeyboardModifier.ControlModifier, dx=140)
    _click(window, aurora, Qt.KeyboardModifier.ControlModifier, dx=140)  # (one of the album's own: counted once)
    assert wait_for(lambda: _js(window, "Selection.count") == 3)
    count = window.findChild(QObject, "selectionBar")
    assert _js(window, "Selection.summary(false)") == "1 album, 2 songs"
    paths = _js(window, "Selection.songPaths()")
    album = objects["library"].albumPaths([_js(window, "Selection.items[0].key")])
    assert paths[:4] == album and len(paths) == 5 and len(set(paths)) == 5

    QTest.keyClick(window, Qt.Key.Key_Escape)
    assert wait_for(lambda: _js(window, "Selection.count") == 0)
    assert wait_for(lambda: not count.property("shown"))
    toast = window.findChild(QObject, "toast")
    assert "Cleared the selection" in str(toast.property("message"))
    _js(window, "toast.action()")  # Undo
    assert wait_for(lambda: _js(window, "Selection.count") == 3)
    assert not warnings, warnings[:3]


def test_dragging_across_songs_selects_them_and_doesnt_play(qapp, app_window):
    """A drag over a list paints a selection; the release isn't also a click (nothing starts playing)."""
    from conftest import wait_for
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    player = objects["player"]
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "songs"))
    assert wait_for(lambda: len(_visible(window, "trackRow")) == 8)
    rows = _visible(window, "trackRow")
    before = player.current.get("path")
    start, end = _at(rows[1]), _at(rows[4])
    a = QPoint(int(start.x() + 140), int(start.y() + 20))
    b = QPoint(int(end.x() + 140), int(end.y() + 20))
    QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
    for k in range(1, 9):
        QTest.mouseMove(window, QPoint(a.x(), a.y() + (b.y() - a.y()) * k // 8))
        qapp.processEvents()
    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
    assert wait_for(lambda: _js(window, "Selection.count") == 4)
    assert [r.property("selected") for r in rows] == [False, True, True, True, True, False, False, False]
    assert player.current.get("path") == before
    assert not _js(window, "PickDrag.painting")
    assert not warnings, warnings[:3]


def test_ctrl_a_selects_the_page_and_shift_click_extends(qapp, app_window):
    from conftest import wait_for
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "songs"))
    assert wait_for(lambda: len(_visible(window, "trackRow")) == 8)
    window.contentItem().forceActiveFocus()
    QTest.keyClick(window, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    assert wait_for(lambda: _js(window, "Selection.count") == 8)
    _js(window, "Selection.clear()")
    rows = _visible(window, "trackRow")
    _click(window, rows[2], Qt.KeyboardModifier.ControlModifier, dx=140)
    _click(window, rows[5], Qt.KeyboardModifier.ShiftModifier, dx=140)
    assert wait_for(lambda: _js(window, "Selection.count") == 4)
    assert [r.property("selected") for r in rows] == [False, False, True, True, True, True, False, False]
    assert not warnings, warnings[:3]


def test_queue_entries_select_and_go_together(qapp, app_window):
    """Queue entries are their own kind: selecting one drops a selection of songs, and the bar removes them (one
    Undo) or moves them up next."""
    from conftest import wait_for

    window, objects, warnings = app_window
    player = objects["player"]
    tracks = objects["library"].allTracks()
    player.playList(tracks[:5], 0)
    player.pause()
    _js(window, "Selection.toggle('x', 0, Selection.itemOf('song', { path: '/a.flac', title: 'A' }))")
    assert _js(window, "Selection.domain") == "music"
    _js(window, "Selection.selectRange('q', player.queueModel, 2, 3, 'queue', Selection.items)")
    assert _js(window, "Selection.domain") == "queue" and _js(window, "Selection.count") == 2
    assert _js(window, "Selection.summary(false)") == "2 songs in the queue"
    QMetaObject.invokeMethod(window.findChild(QObject, "selectionRemoveFromQueue"), "clicked")
    assert wait_for(lambda: player.queueLength == 3)
    assert _js(window, "Selection.count") == 0
    player.undoQueue()
    assert player.queueLength == 5
    assert not warnings, warnings[:3]


def test_a_selection_dragged_onto_a_playlist_is_added_to_it(qapp, app_window):
    """Dragging from a selected song carries the whole selection; dropped on a playlist in the sidebar, its songs
    go in, and the selection ends."""
    from conftest import wait_for
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    user_lib = objects["userLib"]
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "songs"))
    assert wait_for(lambda: len(_visible(window, "trackRow")) == 8)
    rows = _visible(window, "trackRow")
    for r in (rows[4], rows[6]):
        _click(window, r, Qt.KeyboardModifier.ControlModifier, dx=140)
    assert wait_for(lambda: _js(window, "Selection.count") == 2)

    def entry():
        stack = [window.contentItem()]
        while stack:
            item = stack.pop()
            if item.property("text") == "Evening" and item.isVisible() and item.property("pick") is not None:
                return item
            stack.extend(item.childItems())

    target = wait_for(entry)
    assert target is not None
    a = QPoint(int(_at(rows[4]).x() + 140), int(_at(rows[4]).y() + 20))
    t = target.mapToScene(target.boundingRect().center())
    b = QPoint(int(t.x()), int(t.y()))
    QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
    for k in range(1, 13):
        QTest.mouseMove(window, QPoint(a.x() + (b.x() - a.x()) * k // 12, a.y() + (b.y() - a.y()) * k // 12))
        qapp.processEvents()
    assert _js(window, "PickDrag.carrying")
    assert target.property("dropping")
    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
    pid = next(user_lib.playlists.get(i)["id"] for i in range(user_lib.playlists.rowCount()) if user_lib.playlists.get(i)["name"] == "Evening")

    def count():
        user_lib.openPlaylist(pid)
        for _ in range(10):
            qapp.processEvents()
        return user_lib.playlistTracks.rowCount()

    assert wait_for(lambda: count() == 3)  # it had one
    assert _js(window, "Selection.count") == 0 and not _js(window, "PickDrag.carrying")
    assert not warnings, warnings[:3]


def test_every_kind_of_selection_comes_down_to_its_songs(qapp, app_window):
    """userLib.selectionPaths: artists, genres, playlists, folders, albums and plays as their songs, in order and
    once each; an item that's gone (a deleted playlist) leaves the rest."""
    window, objects, warnings = app_window
    user_lib, library = objects["userLib"], objects["library"]
    aurora, blue = library.albumPaths(["k0"]), library.albumPaths(["k1"])
    pid = next(user_lib.playlists.get(i)["id"] for i in range(user_lib.playlists.rowCount()))
    paths = lambda items: list(user_lib.selectionPaths(items))  # noqa: E731
    assert paths([{"kind": "artist", "key": "Blue Harbor"}]) == blue
    assert sorted(paths([{"kind": "genre", "key": "Dream Pop"}])) == sorted(aurora + blue)
    assert paths([{"kind": "playlist", "key": str(pid)}]) == [aurora[1]]
    folder = aurora[0].rsplit("/", 1)[0]
    assert paths([{"kind": "folder", "key": folder}]) == aurora
    assert paths([{"kind": "song", "key": blue[0]}, {"kind": "album", "key": "k1"}, {"kind": "playlist", "key": "999"}]) == blue
    assert paths([{"kind": "history", "key": "1", "path": aurora[2]}, {"kind": "queue", "key": "0", "path": aurora[2]}]) == [aurora[2]]
    assert paths([]) == []


def test_counts_are_written_with_thousands_separators(qapp, app_window):
    """Issue 107: counts in the thousands are grouped, as your language writes them or as chosen."""
    import pathlib

    from PySide6.QtQml import QQmlComponent, qmlEngine

    import hallucinate

    window, objects, warnings = app_window
    shell = objects["shell"]
    qml_dir = pathlib.Path(hallucinate.__file__).parent / "qml"
    comp = QQmlComponent(qmlEngine(window))
    comp.setData(b'import QtQuick\nimport "." \nQtObject { function num(n, d) { return Theme.num(n, d) } }',
                 QUrl.fromLocalFile(str(qml_dir / "NumProbe.qml")))
    probe = comp.create()
    assert probe is not None, comp.errorString()

    def num(n, d=0):
        return QMetaObject.invokeMethod(probe, "num", Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", n), Q_ARG("QVariant", d))

    expected = {"comma": ("12,345", "1,234,567", "999", "12.5"), "period": ("12.345", "1.234.567", "999", "12,5"),
                "space": ("12\u202f345", "1\u202f234\u202f567", "999", "12.5"), "none": ("12345", "1234567", "999", "12.5")}
    try:
        for fmt, (a, b, c, d) in expected.items():
            shell.setUiValue("numberFormat", fmt)
            qapp.processEvents()
            assert (num(12345), num(1234567), num(999), num(12.5, 1)) == (a, b, c, d), fmt
        shell.setUiValue("numberFormat", "locale")
        assert num(12345) and num(None) == ""
    finally:
        shell.setUiValue("numberFormat", "locale")
    assert not warnings, warnings[:3]


def test_the_selection_bar_fits_the_window(qapp, app_window):
    """Issue 111: at small and large widths the bar's last actions were off its end, with nothing to say so.
    Now it shortens labels and moves actions into More until it fits; what's moved is in More."""
    import time

    from conftest import wait_for
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "albums"))

    def items(root=None):
        stack = [root or window.contentItem()]
        while stack:
            item = stack.pop()
            yield item
            stack.extend(item.childItems())

    def named(name):
        return [i for i in items() if i.objectName() == name and i.isVisible()]

    assert wait_for(lambda: len(named("albumCard")) == 2)
    for card in named("albumCard"):
        p = card.mapToScene(QPointF(0, 0))
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier,
                         QPoint(int(p.x() + 40), int(p.y() + 40)))
    bar = window.findChild(QObject, "selectionBar")
    assert wait_for(lambda: bar.property("shown"))
    flick = next(i for i in items(bar) if "Flickable" in i.metaObject().className())
    for width in (700, 900, 1100, 1400, 1900):
        window.resize(width, 800)
        end = time.monotonic() + 0.5
        while time.monotonic() < end:  # the window lays out, then the bar fits itself in
            qapp.processEvents()
            time.sleep(0.005)
        level = bar.property("level")
        assert flick.property("contentWidth") <= flick.width() + 1, (width, level)  # it all shows
        if level >= 2:
            more = next(i for i in items(bar) if i.objectName() == "selectionMore")
            assert more.isVisible()
    assert bar.property("level") == 0  # with room, everything is back in the bar

    # Issue 116: Now Playing hides the bar; closing it brings it back, the selection kept
    view = window.findChild(QObject, "nowPlayingView")
    view.setProperty("open", True)
    assert wait_for(lambda: not bar.isVisible())
    view.setProperty("open", False)
    assert wait_for(lambda: bar.isVisible()) and _js(window, "Selection.count") == 2

    # Issue 117: going between sizes it goes straight to the layout that fits, without trying the wider ones
    # again on each step (they flickered by)
    from PySide6.QtCore import SIGNAL

    seen = []
    QObject.connect(bar, SIGNAL("levelChanged()"), lambda: seen.append(bar.property("level")))
    for width in (700, 1900, 700, 1900, 700):
        seen.clear()
        window.resize(width, 800)
        end = time.monotonic() + 0.4
        while time.monotonic() < end:
            qapp.processEvents()
            time.sleep(0.005)
        # (the page's own width can settle in two steps, the sidebar narrowing after the window)
        assert len(seen) <= 2 and (bar.property("level") == 0 or 0 not in seen), (width, seen)
    assert not warnings, warnings[:3]


def test_long_titles_glide_while_playing(qapp, app_window):
    """Issue 112: a title too long for the player bar glides to its end and back while playing, stops (back to
    the start) when paused, starts over with a new title, and stays put when switched off or with reduced
    motion."""
    import pathlib
    import time

    from PySide6.QtQml import QQmlComponent, qmlEngine

    import hallucinate

    window, objects, warnings = app_window
    shell = objects["shell"]
    qml_dir = pathlib.Path(hallucinate.__file__).parent / "qml"
    comp = QQmlComponent(qmlEngine(window))
    comp.setData(b'import QtQuick\nimport "."\nItem { width: 400; height: 40\n'
                 b'  MarqueeText { objectName: "probe"; width: 120; height: 20; active: false\n'
                 b'    text: "A very long song title that cannot possibly fit in this space at all" } }',
                 QUrl.fromLocalFile(str(qml_dir / "MarqueeProbe.qml")))
    holder = comp.create()
    assert holder is not None, comp.errorString()
    try:
        holder.setParentItem(window.contentItem())
        holder.setPosition(QPointF(window.width() / 2, window.height() / 2))
        from PySide6.QtCore import QPoint
        from PySide6.QtTest import QTest

        QTest.mouseMove(window, QPoint(5, window.height() - 5))  # (pointing at it would make it glide too)
        m = holder.findChild(QObject, "probe")

        def settle(ms):
            end = time.monotonic() + ms / 1000
            while time.monotonic() < end:
                qapp.processEvents()
                time.sleep(0.005)

        settle(50)
        assert m.property("overflows") and not m.property("scrolling")  # paused: still, ending in …
        m.setProperty("active", True)
        settle(2600)  # it waits a moment, then glides
        assert m.property("scrolling") and m.property("offset") > 5
        m.setProperty("text", "Another quite long title for the next song that also overflows")
        assert m.property("offset") == 0  # a new song starts at the beginning
        m.setProperty("active", False)
        settle(30)
        assert not m.property("scrolling") and m.property("offset") == 0
        try:
            shell.setUiValue("marquee", "off")
            m.setProperty("active", True)
            settle(30)
            assert not m.property("scrolling")
        finally:
            shell.setUiValue("marquee", "playing")
        m.setProperty("text", "Short")
        settle(30)
        assert not m.property("overflows") and not m.property("scrolling")
    finally:
        holder.setParentItem(None)
        holder.deleteLater()  # (now, while its engine and window stand)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not warnings, warnings[:3]


# Issue 113: Now Playing's text and controls ran off a small window. Whatever the window's size, everything
# Now Playing shows stays inside it.
def _visible_items(root):
    stack = [root]
    while stack:
        item = stack.pop()
        if not item.isVisible() or item.opacity() == 0:
            continue
        yield item
        stack.extend(item.childItems())


@pytest.mark.parametrize("lyrics", [False, True])
@pytest.mark.parametrize("size", [(900, 600), (885, 580), (760, 520), (640, 480), (520, 700), (1280, 800),
                                  (2560, 1080), (1000, 1400)])
def test_now_playing_fits_the_window(qapp, app_window, size, lyrics, tmp_path):
    import os
    import time

    from conftest import wait_for

    window, objects, warnings = app_window
    user_lib, player = objects["userLib"], objects["player"]
    view = window.findChild(QObject, "nowPlayingView")
    # (a tiling window manager can make the window smaller than it asks to be: the tester's was 885×580)
    window.setProperty("minimumWidth", 0)
    window.setProperty("minimumHeight", 0)
    window.resize(*size)
    if not player.property("hasTrack"):
        from audio import encode

        song = encode(tmp_path / "np.flac", "flac", seconds=3, title="Np")
        title = "An Extraordinarily Long Song Title That Goes On (Extended Twelve-Inch Remix, Remastered 2024)"
        player.playList([{"id": 99, "path": str(song), "title": title, "artist": "The Extraordinarily Long Named "
                          "Orchestra and Choir", "album": "A Very Long Album Name, Volume Two", "year": 2024,
                          "genre": "Dream Pop, Shoegaze, Ambient", "duration": 3, "sample_rate": 44100,
                          "codec": "FLAC"}], 0)
        assert wait_for(lambda: player.property("hasTrack"), timeout=5)
    view.setProperty("open", True)
    view.setProperty("lyricsMode", lyrics)
    end = time.monotonic() + 0.8
    while time.monotonic() < end:
        qapp.processEvents()
        time.sleep(0.005)
    content = view.findChild(QObject, "nowPlayingContent")
    assert content is not None
    w, h = window.width(), window.height()
    out = []
    for item in _visible_items(content):
        if item.width() < 1 or item.height() < 1:
            continue
        tl = item.mapToScene(QPointF(0, 0))
        br = item.mapToScene(QPointF(item.width(), item.height()))
        if tl.x() < -1 or tl.y() < -1 or br.x() > w + 1 or br.y() > h + 1:
            out.append((item.objectName() or item.metaObject().className(), round(tl.x()), round(tl.y()),
                        round(br.x()), round(br.y())))
    shots = os.environ.get("NP_SHOTS")
    if shots:
        window.grabWindow().save(os.path.join(shots, f"np-{w}x{h}{'-lyrics' if lyrics else ''}.png"))
    assert not out, (w, h, out[:6])
    assert not warnings, warnings[:3]


def test_an_accent_colour_of_your_own(qapp, app_window):
    """Issue 129: a colour picker for the accent, beside the presets: it shows the colour live, Use keeps it
    (and remembers it among the recent ones), Cancel goes back to the one before."""
    import time

    window, objects, warnings = app_window
    manager, shell = objects["themeManager"], objects["shell"]

    def settle(ms):
        end = time.monotonic() + ms / 1000
        while time.monotonic() < end:
            qapp.processEvents()
            time.sleep(0.005)

    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    settle(300)
    picker = window.findChild(QObject, "colorPicker")
    assert picker is not None
    before = manager.property("accentOverride")
    QMetaObject.invokeMethod(picker, "openWith", Q_ARG("QVariant", before))  # as the + swatch opens it
    settle(200)
    assert picker.property("opened")
    picker.setProperty("hue", 0.0)
    picker.setProperty("sat", 1.0)
    picker.setProperty("val", 1.0)
    settle(200)
    assert manager.property("accentOverride") == "#ff0000"  # shown live
    QMetaObject.invokeMethod(picker, "cancel")
    settle(200)
    assert manager.property("accentOverride") == before  # Cancel goes back
    QMetaObject.invokeMethod(picker, "openWith", Q_ARG("QVariant", "#2ec4b6"))
    picker.setProperty("val", 0.5)
    settle(100)
    chosen = picker.property("hex")
    QMetaObject.invokeMethod(picker, "use")
    settle(200)
    assert manager.property("accentOverride") == chosen and not picker.property("opened")
    assert plain(shell.property("ui"))["recentAccents"].split(",")[0] == chosen
    manager.setAccentOverride(before)
    assert not warnings, warnings[:3]


def test_collapsed_sidebar_shows_scan_progress(qapp, app_window):
    """Issue 146, and the activity indicator it grew into: whatever runs in the background (a scan, loudness being
    measured, ...) shows at the foot of the sidebar, a ring when it's collapsed; it opens a list of everything
    running, each with Stop."""
    from conftest import wait_for

    window, objects, warnings = app_window
    shell, library, rg = objects["shell"], objects["library"], objects["replayGain"]
    library._scanning, library._scan_seen, library._scan_hint = True, 25, 100
    library.scanningChanged.emit()
    library.scanProgressChanged.emit()
    try:
        shell.setSidebarCollapsed(True)
        for _ in range(3):
            qapp.processEvents()
        act = find_item(window, "activityIndicator")
        assert act.property("visible") and act.property("compact")
        assert len(act.property("jobs").toVariant()) == 1
        # loudness being measured too: two jobs, the scan first
        rg._albums = ["k0"]
        rg._total_tracks, rg._done_tracks = 10, 4
        rg.changed.emit()
        qapp.processEvents()
        jobs = act.property("jobs").toVariant()
        assert [j["key"] for j in jobs] == ["scan", "loudness"]
        assert jobs[1]["label"] == "Measuring loudness: 4 of 10 songs" and abs(jobs[1]["fraction"] - 0.4) < 1e-6
        popup = window.findChild(QObject, "activityPopup")
        QMetaObject.invokeMethod(popup, "open")
        assert wait_for(lambda p=popup: p.property("opened"), timeout=2)

        def in_popup(item, name):
            for child in item.childItems():
                if child.objectName() == name:
                    return child
                found = in_popup(child, name)
                if found is not None:
                    return found
            return None
        stop = in_popup(popup.property("contentItem"), "activityStop_scan")
        stop.clicked.emit()
        assert library._scan_stop.is_set()  # the scan stops between files
        QMetaObject.invokeMethod(popup, "close")
        shell.setSidebarCollapsed(False)
        for _ in range(3):
            qapp.processEvents()
        assert act.property("visible") and not act.property("compact")
        del act, popup, stop
    finally:
        library._scan_stop.clear()
        rg._albums, rg._total_tracks, rg._done_tracks = [], 0, 0
        rg.changed.emit()
        library._scanning, library._scan_seen, library._scan_hint = False, 0, 0
        library.scanningChanged.emit()
        library.scanProgressChanged.emit()
        shell.setSidebarCollapsed(False)
    assert not warnings, warnings[:3]


def test_recap_numbers_follow_the_numbers_setting(qapp, app_window):
    """Issue 145: the recap's counts were shown as bare numbers, whatever Settings → Appearance → Numbers said."""
    import pathlib

    src = (pathlib.Path(__file__).parent.parent / "hallucinate" / "qml" / "RecapPage.qml").read_text()
    assert "text: Theme.num(modelData[0])" in src
    assert "Theme.num(page.hoursText(" in src
    assert 'v: Theme.num(page.rc.discoveryCount' in src and 'v: Theme.num(page.rc.albumsAdded' in src


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
@pytest.mark.parametrize("language", ["de", "fr", "pt", "pseudo"])
def test_every_page_in_another_language(qapp, app_window, language):
    """French (and the pseudo-language: every word longer and accented) on every page, at a roomy and a narrow
    width: the words change at once, nothing spills out of its card, and no binding breaks on the way."""
    from PySide6.QtQuick import QQuickItem

    window, objects, warnings = app_window
    i18n = objects["i18n"]
    try:
        i18n.setLanguage(language)
        assert i18n.language == language
        qapp.processEvents()
        problems = []
        before = len(warnings)
        with listening_extras(objects):
            for width in (1100, 760):
                window.resize(width, 900)
                for page in PAGES + ("stations", "podcasts"):
                    assert QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection,
                                                    Q_ARG("QVariant", page))
                    for _ in range(4):
                        qapp.processEvents()
                    found = overflowing(window)
                    for _ in range(20):  # (a busy machine lays a card out a pass or more late: a real spill stays)
                        if not found:
                            break
                        for _ in range(4):
                            qapp.processEvents()
                        found = overflowing(window)
                    problems += [f"{width} {page}: {p}" for p in found]
        new = [w for w in warnings[before:] if "TypeError" in w or "ReferenceError" in w]
        assert not new, "\n".join(new[:10])
        assert not problems, "\n".join(problems[:25])
        if language == "fr":
            texts = {item.property("text") for item in window.findChildren(QQuickItem)
                     if isinstance(item.property("text"), str)}
            assert "Paramètres" in texts or "Podcasts" in texts
            assert "Settings" not in texts
        if language in ("de", "pt"):
            texts = {item.property("text") for item in window.findChildren(QQuickItem)
                     if isinstance(item.property("text"), str)}
            assert ("Einstellungen" if language == "de" else "Configurações") in texts
    finally:
        i18n.setLanguage("en")
        qapp.processEvents()


def test_the_window_has_rounded_corners_with_its_own_title_bar(qapp, app_window):
    """#151: with the title bar built in, the window's corners are rounded like the panels inside it (see-through
    beyond the curve); square when maximized or switched off, and with the system's own frame."""
    window, objects, warnings = app_window
    shell = objects["shell"]
    radius_before = window.property("cornerRadius")
    try:
        shell.setCustomTitleBar(True)
        shell.setUiValue("roundWindow", "1")
        qapp.processEvents()
        if window.property("cornerRadius") == 0:
            pytest.skip("no masking with this renderer (software): the corners stay square")
        assert window.property("cornerRadius") == 34  # the panels' 24, and the 10 between them and the edge
        window.show()
        for _ in range(6):
            qapp.processEvents()
        image = window.grabWindow()
        assert image.pixelColor(1, 1).alpha() < 40  # past the curve: see-through
        assert image.pixelColor(image.width() // 2, image.height() // 2).alpha() == 255
        shell.setUiValue("roundWindow", "0")
        assert window.property("cornerRadius") == 0
        shell.setUiValue("roundWindow", "1")
        window.showMaximized()
        qapp.processEvents()
        assert window.property("cornerRadius") == 0
        window.showNormal()
        shell.setCustomTitleBar(False)
        assert window.property("cornerRadius") == 0
    finally:
        shell.setCustomTitleBar(False)
        shell.setUiValue("roundWindow", "1")
    assert radius_before == 0  # (the tests run with the system's frame)


def test_sounds_like_this_in_a_song_s_menu_and_settings(qapp, app_window):
    """Discover's Sounds like this: in a song's menu while it's switched on (not for a stream), gone when it's off;
    its settings in Settings → Discover."""
    window, objects, warnings = app_window
    shell = objects["shell"]
    menu = window.findChild(QObject, "trackMenu")
    path = objects["library"].allTracks()[0]["path"]

    def items(p):  # (how many entries the menu has for `p`; the submenu is one of them when it's there)
        QMetaObject.invokeMethod(menu, "show", Q_ARG("QVariant", p), Q_ARG("QVariant", "T"),
                                 Q_ARG("QVariant", "songs"), Q_ARG("QVariant", 0))
        qapp.processEvents()
        n = menu.property("count"), menu.property("canLike")
        QMetaObject.invokeMethod(menu, "close")
        qapp.processEvents()
        return n

    on, can = items(path)
    assert can is True
    assert items("http://radio.example/stream")[1] is False
    shell.setFeature("soundsLike", False)
    try:
        off, can = items(path)
        assert can is False and off == on - 1
    finally:
        shell.setFeature("soundsLike", True)
    assert items(path) == (on, True)
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    qapp.processEvents()
    box = window.findChild(QObject, "soundsLikeSettings")
    assert box is not None and box.property("visible")
    assert window.findChild(QObject, "soundsLikeWhen") is not None
    assert not [w for w in warnings if "soundsLike" in w or "TrackMenu" in w], warnings[:3]


def test_discover_and_sounds_like_settings_change_when_chosen(qapp, app_window):
    """Choosing in Settings → Discover's combos changes the setting, and the combo shows it (they used to snap back:
    the setters weren't reachable from the page)."""
    window, objects, warnings = app_window
    discover, like = objects["discover"], objects["soundsLike"]
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    qapp.processEvents()

    def choose(name, i):
        row = window.findChild(QObject, name)
        assert row is not None, name
        QMetaObject.invokeMethod(row, "chosen", Q_ARG(int, i))
        qapp.processEvents()
        return [c for c in row.children() if c.property("selection") is not None][0]  # (its combo)

    assert choose("forgottenDays", 3).property("currentIndex") == 3 and discover.forgottenDays == 365
    assert choose("mixCount", 1).property("currentIndex") == 1 and discover.mixCount == 2
    assert choose("mixSize", 3).property("currentIndex") == 3 and discover.mixSize == 100
    assert choose("mixFresh", 2).property("currentIndex") == 2 and discover.fresh == "more"
    assert "2 mixes" in choose("mixCount", 1).property("model")[1]  # (an English plural, not "2 mix(es)")

    def pick(name, value):
        QMetaObject.invokeMethod(window.findChild(QObject, name), "picked", Q_ARG("QVariant", value))
        qapp.processEvents()
    pick("soundsLikeWhen", "ask")
    pick("soundsLikeOrder", "alike")
    pick("soundsLikeSize", 100)
    assert (like.when, like.order, like.size) == ("ask", "alike", 100)
    assert not [w for w in warnings if "is not a function" in w], warnings[:3]


def test_discover_online_shelves_and_the_wishlist(qapp, app_window, tmp_path):
    """Discover's online shelves (off unless chosen) and the wishlist: offered once, shown when on and found,
    gone when off; a release and an artist like yours have their cards, a wish its row."""
    import time

    from conftest import wait_for

    from hallucinate.core import online_discover as od
    from hallucinate.core.db import Database

    window, objects, warnings = app_window
    shell, online = objects["shell"], objects["onlineDiscover"]
    db = Database(tmp_path / "library.db")
    artist = db.conn.execute("SELECT album_artist FROM tracks LIMIT 1").fetchone()[0]
    key = od.fold(artist)
    od.remember_mbid(db, key, artist, "11111111-1111-1111-1111-000000000001", time.time())
    today = time.strftime("%Y-%m-%d")
    od.store_releases(db, key, [{"id": "11111111-1111-1111-1111-000000000002", "title": "Brand New", "kind": "Album",
                                 "extra": [], "date": today, "artist": artist}], time.time())
    od.store_similar(db, key, "listenbrainz", [{"name": "Somebody Else", "score": 1.0, "url": "https://listenbrainz.org/"}],
                     time.time())
    od.wish(db, "album", "Somebody Else", "Their Record", now=time.time())
    db.close()

    def go():
        QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "discover"))
        qapp.processEvents()
        return window.findChild(QObject, "pageStack").property("currentItem")

    page = go()
    assert wait_for(lambda: online.wishlist, timeout=10)
    offer = page.findChild(QObject, "onlineOffer")
    assert offer is not None and offer.property("visible")  # (offered while both are off)
    assert not page.findChild(QObject, "newReleasesShelf").property("visible")
    assert page.findChild(QObject, "wishlistShelf").property("visible")  # (the wishlist is on, and has a wish)
    shell.setFeature("discoverNewReleases", True)
    shell.setFeature("discoverSimilar", True)
    try:
        net_off = __import__("hallucinate.core.net", fromlist=["net"])
        net_off.set_offline(True)  # (shown from what's kept; nothing asked here)
        online.open()
        assert wait_for(lambda: online.newReleases and online.similarArtists, timeout=10)
        qapp.processEvents()
        assert not offer.property("visible")
        assert page.findChild(QObject, "newReleasesShelf").property("visible")
        assert wait_for(lambda: find_item(window, "release_0") is not None and find_item(window, "similar_0") is not None)
        assert find_item(window, "wish_0") is not None
    finally:
        net_off.set_offline(False)
        shell.setFeature("discoverNewReleases", False)
        shell.setFeature("discoverSimilar", False)
    qapp.processEvents()
    assert not page.findChild(QObject, "newReleasesShelf").property("visible")
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    qapp.processEvents()
    assert window.findChild(QObject, "discoverOnlineSettings") is not None
    assert not [w for w in warnings if "Discover" in w or "onlineDiscover" in w or "Settings" in w], warnings[:5]


def test_discover_concerts_nearby(qapp, app_window, tmp_path):
    """Concerts near you (off unless chosen): a show kept for the place chosen has its row, with Tickets; the
    settings have the place, the distance and the key."""
    import datetime
    import time

    from conftest import wait_for
    from PySide6.QtCore import QSettings

    from hallucinate.core import concerts
    from hallucinate.core import online_discover as od
    from hallucinate.core.db import Database

    window, objects, warnings = app_window
    shell, online = objects["shell"], objects["onlineDiscover"]
    db = Database(tmp_path / "library.db")
    artist = db.conn.execute("SELECT album_artist FROM tracks LIMIT 1").fetchone()[0]
    place = concerts.place_key(45.7578, 4.832, 50)
    soon = (datetime.date.today() + datetime.timedelta(days=12)).isoformat()
    concerts.store(db, od.fold(artist), place, [{"id": "g1", "artist": artist, "name": artist, "date": soon,
                                                 "time": "20:00:00", "venue": "Le Transbordeur", "city": "Lyon",
                                                 "country": "France", "status": "",
                                                 "link": "https://www.ticketmaster.fr/x"}], time.time())
    db.close()
    settings = QSettings()
    for k, v in (("concertPlace", "Lyon"), ("concertPlaceName", "Lyon, France"), ("concertLat", 45.7578),
                 ("concertLon", 4.832), ("concertRadius", 50)):
        settings.setValue(f"discoverOnline/{k}", v)
    net = __import__("hallucinate.core.net", fromlist=["net"])
    net.set_offline(True)  # (shown from what's kept; nothing asked here)
    shell.setFeature("discoverConcerts", True)
    try:
        QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "discover"))
        qapp.processEvents()
        page = window.findChild(QObject, "pageStack").property("currentItem")
        online.open()
        assert wait_for(lambda: online.concerts, timeout=10)
        qapp.processEvents()
        assert page.findChild(QObject, "concertsShelf").property("visible")
        assert wait_for(lambda: find_item(window, "concert_0") is not None)
        assert find_item(window, "concertTickets") is not None
        QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
        qapp.processEvents()
        for name in ("concertPlace", "concertRadius", "concertFollow", "concertPlaceFound"):
            assert window.findChild(QObject, name) is not None, name
    finally:
        net.set_offline(False)
        shell.setFeature("discoverConcerts", False)
        settings.remove("discoverOnline")
    assert not [w for w in warnings if "Discover" in w or "oncert" in w or "Settings" in w], warnings[:5]


def test_playing_on_several_speakers_together(qapp, app_window):
    """The cast menu offers Play on several when two or more AirPlay speakers or Snapcast rooms are found; its
    dialog lists only those, and Play together starts a group of the ticked ones."""
    from conftest import wait_for

    window, objects, warnings = app_window
    casting = objects["casting"]

    def popup_item(name):  # (a dialog's items are its own, not the window's)
        found = QMetaObject.invokeMethod(window, "findItem", Qt.ConnectionType.DirectConnection,
                                         Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", name),
                                         Q_ARG("QVariant", dialog.property("contentItem").parentItem()))
        return found if isinstance(found, QObject) else None
    made = []

    class Never:
        def __init__(self, device, server):
            made.append(device)
            from PySide6.QtCore import QObject as _Q

            self.name = device["name"]
            self._q = _Q()

        def connect_device(self):
            raise OSError("not really")

        def close(self, stop_device=True):
            pass

    casting.session_factories["group"] = Never
    speakers = [
        {"id": "air:1", "kind": "airplay", "name": "Kitchen", "model": "", "host": "192.168.1.30", "port": 7000},
        {"id": "air:2", "kind": "airplay", "name": "Bedroom", "model": "", "host": "192.168.1.31", "port": 7000},
        {"id": "cc:1", "kind": "chromecast", "name": "TV", "model": "", "host": "192.168.1.32", "port": 8009}]
    casting.discover = lambda _servers: [dict(s) for s in speakers]  # (what the menu's own search finds too)
    casting._devices = [dict(s) for s in speakers]
    casting.devicesChanged.emit()
    menu = window.findChild(QObject, "castMenu")
    QMetaObject.invokeMethod(menu, "open", Qt.ConnectionType.DirectConnection)
    qapp.processEvents()
    several = menu.findChild(QObject, "castSeveral")
    assert several is not None and several.property("visible")
    dialog = menu.findChild(QObject, "castGroupDialog")
    QMetaObject.invokeMethod(dialog, "open", Qt.ConnectionType.DirectConnection)
    assert wait_for(lambda: popup_item("castGroup_air:1") is not None)
    assert popup_item("castGroup_cc:1") is None  # (a Chromecast can't be kept in step)
    play = popup_item("castGroupPlay")
    assert not play.property("enabled")
    for name in ("castGroup_air:1", "castGroup_air:2"):
        popup_item(name).setProperty("checked", True)
        QMetaObject.invokeMethod(popup_item(name), "toggled", Qt.ConnectionType.DirectConnection)
    qapp.processEvents()
    assert play.property("enabled")
    QMetaObject.invokeMethod(dialog, "accept", Qt.ConnectionType.DirectConnection)
    assert wait_for(lambda: made, timeout=5)
    assert made[0]["kind"] == "group" and sorted(made[0]["name"].split(" + ")) == ["Bedroom", "Kitchen"]
    assert wait_for(lambda: not casting.connecting, timeout=5)
    casting._devices = []
    casting.devicesChanged.emit()
    assert not [w for w in warnings if "CastMenu" in w], warnings[:3]


def test_discover_song_shelves_show_their_songs(qapp, app_window):
    """Songs you used to love and Deep cuts showed their buttons but no songs: a ListView sized to its own contents
    starts at no height, so it never made a row. Five rows show, the rest with Show all."""
    from conftest import wait_for

    window, objects, warnings = app_window
    discover, library = objects["discover"], objects["library"]
    tracks = [dict(t, reason="Played 12 times, last in 2024", durText="3:20") for t in library.allTracks()]
    assert len(tracks) >= 6
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "discover"))
    qapp.processEvents()
    assert wait_for(lambda: not discover.loading, timeout=10)
    discover.forgottenSongs.set_items(tracks[:6])
    discover.deepCuts.set_items(tracks[:3])
    qapp.processEvents()
    for shelf, n in (("shelf_discoverForgottenSongs", 5), ("shelf_discoverDeepCuts", 3)):
        item = find_item(window, shelf)
        assert item is not None and item.property("visible")
        assert wait_for(lambda: item.property("height") > 60 * n, timeout=5), (shelf, item.property("height"))
    assert not [w for w in warnings if "DiscoverPage" in w or "TrackRow" in w], warnings[:3]


def test_a_daily_mix_shows_its_songs_before_playing(qapp, app_window):
    """Clicking a daily mix shows its songs (to look through before playing); one of them plays the mix from it.
    Settings → Discover → Clicking a mix: Plays it, plays straight away instead."""
    from conftest import wait_for

    window, objects, warnings = app_window
    discover, library, player = objects["discover"], objects["library"], objects["player"]
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "discover"))
    wait_for(lambda: False, timeout=0.5)  # (Home may have asked for the mixes already: let that finish first)
    assert wait_for(lambda: not discover.loading, timeout=10)
    songs = [dict(t, durText="3:20") for t in library.allTracks()[:5]]
    discover._mix_songs = [songs]
    discover._mixes = [{"title": "Mix one", "subtitle": "Aurora Vale and more", "count": 5, "minutes": 17, "arts": []}]
    discover.changed.emit()
    qapp.processEvents()
    page = window.findChild(QObject, "pageStack").property("currentItem")
    assert discover.mixClick == "preview"
    QMetaObject.invokeMethod(page, "openMix", Q_ARG("QVariant", 0))
    preview = page.findChild(QObject, "mixPreview")
    assert wait_for(lambda: preview.property("opened"), timeout=3)
    assert len(preview.property("songs")) == 5 and not player.playing
    def walk(item):
        for child in item.childItems():
            if child.objectName() == "mixPreviewSongs":
                return child
            found = walk(child)
            if found is not None:
                return found
    rows = walk(preview.property("contentItem"))
    assert rows is not None and wait_for(lambda: rows.property("count") == 5)
    played = []  # (the seeded songs aren't real audio: what the mix hands the player is what's checked)
    real_play = player.playList
    player.playList = lambda tracks, start=0: played.append(([t["path"] for t in tracks], start))
    try:
        discover.playMixFrom(0, 2)  # (what double-clicking the third song does)
        assert played == [([s["path"] for s in songs], 2)]
        QMetaObject.invokeMethod(preview, "close")
        discover.setMixClick("play")
        assert discover.mixClick == "play"
        QMetaObject.invokeMethod(page, "openMix", Q_ARG("QVariant", 0))
        qapp.processEvents()
        assert played[-1] == ([s["path"] for s in songs], 0) and not preview.property("opened")
    finally:
        player.playList = real_play
        discover.setMixClick("preview")
    assert not [w for w in warnings if "DiscoverPage" in w or "TrackRow" in w], warnings[:3]


def test_wake_up_alarm_settings_and_sending_a_playlist_to_listenbrainz(qapp, app_window):
    """The alarm's options show only once it's switched on, with the playlists to choose from; a playlist can go
    to ListenBrainz only when connected to listenbrainz.org."""
    from conftest import wait_for
    from PySide6.QtCore import QSettings

    window, objects, warnings = app_window
    alarm, user_lib, lb = objects["alarm"], objects["userLib"], objects["listenbrainz"]
    QSettings("hallucinate", "hallucinate").remove("alarm")
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    qapp.processEvents()
    assert find_item(window, "alarmOn").property("visible") and find_item(window, "alarmOptions") is None
    pid = user_lib.createPlaylist("Mornings")
    try:
        alarm.setOn(True)
        assert wait_for(lambda: find_item(window, "alarmOptions") is not None)
        assert find_item(window, "alarmOptions").property("visible")
        assert "Next:" in find_item(window, "alarmNext").property("text")
        combo = find_item(window, "alarmPlaylist")
        assert wait_for(lambda: "Mornings" in combo.property("model"))
        assert find_item(window, "alarmDay_0").property("checked") and not find_item(window, "alarmDay_6").property("checked")
        alarm.setDay(6, True)
        qapp.processEvents()
        assert find_item(window, "alarmDay_6").property("checked")

        QMetaObject.invokeMethod(window, "openPlaylist", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", pid),
                                 Q_ARG("QVariant", "Mornings"))
        qapp.processEvents()
        page = window.findChild(QObject, "pageStack").property("currentItem")
        menu = page.findChild(QObject, "playlistMenu")
        item = page.findChild(QObject, "sendToListenBrainz")
        QMetaObject.invokeMethod(menu, "open")
        assert wait_for(lambda: menu.property("opened"), timeout=3)
        assert item is not None and not item.property("visible")  # (not connected)
        lb._token, lb._user = "token", "listener"
        lb.connectionChanged.emit()
        qapp.processEvents()
        assert item.property("visible")
        QMetaObject.invokeMethod(menu, "close")
        qapp.processEvents()
    finally:
        lb._token, lb._user = "", ""
        lb.connectionChanged.emit()
        alarm.setOn(False)
        user_lib.deletePlaylist(pid)
        QSettings("hallucinate", "hallucinate").remove("alarm")
    assert not warnings, warnings[:3]


def test_listenbrainz_playlists_on_discover(qapp, app_window):
    """ListenBrainz's weekly playlists: a shelf only when switched on and connected to listenbrainz.org, a card
    that says how many of its songs you have, and its preview with the songs you don't (to wish for)."""
    from conftest import wait_for

    window, objects, warnings = app_window
    shell, lp, lb, library = objects["shell"], objects["lbPlaylists"], objects["listenbrainz"], objects["library"]
    songs = [dict(t, durText="3:20") for t in library.allTracks()[:2]]
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "discover"))
    qapp.processEvents()
    page = window.findChild(QObject, "pageStack").property("currentItem")
    shelf = page.findChild(QObject, "lbPlaylistsShelf")
    assert shelf is not None and not shelf.property("visible")  # (off unless chosen)
    shell.setFeature("discoverLbPlaylists", True)
    try:
        qapp.processEvents()
        assert not shelf.property("visible")  # (and not without ListenBrainz connected)
        lb._token, lb._user = "token", "listener"  # connected, without asking anyone
        lp._wanted = False  # (nothing fetched: the playlists below are what's shown)
        lb.connectionChanged.emit()
        lp._songs = [songs]
        lp._missing = [[{"artist": "New Artist", "title": "New One", "album": "New Album"}]]
        lp._mixes = [{"title": "Weekly Jams", "subtitle": "From ListenBrainz, 2026-12-07", "date": "2026-12-07",
                      "note": "2 of 3 songs in your library", "count": 2, "minutes": 7, "arts": [],
                      "url": "https://listenbrainz.org/playlist/22222222-2222-4222-8222-222222222222/"}]
        lp.changed.emit()
        qapp.processEvents()
        assert shelf.property("visible")
        card = find_item(window, "lbPlaylist_0")
        assert card is not None
        texts = {c.property("text") for c in card.findChildren(QObject) if isinstance(c.property("text"), str)}
        assert "2 of 3 songs in your library" in texts and "Weekly Jams" in texts
        QMetaObject.invokeMethod(page, "previewPlaylist", Q_ARG("QVariant", 0))
        preview = page.findChild(QObject, "mixPreview")
        assert wait_for(lambda: preview.property("opened"), timeout=3)
        assert len(preview.property("songs")) == 2 and len(preview.property("missing")) == 1
        assert preview.property("canWish")
        QMetaObject.invokeMethod(preview, "close")
        qapp.processEvents()
    finally:
        shell.setFeature("discoverLbPlaylists", False)
        lb._token, lb._user = "", ""
        lb.connectionChanged.emit()
    qapp.processEvents()
    assert not shelf.property("visible")
    assert not [w for w in warnings if "DiscoverPage" in w or "MixPreview" in w], warnings[:3]


def test_like_what_is_playing_from_the_player_bar_or_with_h(qapp, app_window, tmp_path):
    """A heart beside the playing song in the player bar likes it in one click (and unlikes it); H does the same
    from anywhere, saying which. Settings → Appearance can hide the heart; a station's song has none."""
    from conftest import wait_for
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    player, user_lib, shell = objects["player"], objects["userLib"], objects["shell"]
    from audio import encode

    song = encode(tmp_path / "like.flac", "flac", seconds=3, title="Like me")
    player.playList([{"id": 99, "path": str(song), "title": "Like me", "artist": "A", "album": "B", "duration": 3}], 0)
    assert wait_for(lambda: player.hasTrack)
    player.pause()
    path = player.current["path"]
    heart = find_item(window, "barLike")
    assert heart is not None and heart.property("visible")
    was = user_lib.isLiked(path)
    QMetaObject.invokeMethod(heart, "clicked")
    assert wait_for(lambda: user_lib.isLiked(path) != was)
    assert wait_for(lambda: heart.property("active") == (not was))
    window.requestActivate()
    window.contentItem().forceActiveFocus()
    QTest.keyClick(window, Qt.Key.Key_H)
    assert wait_for(lambda: user_lib.isLiked(path) == was)
    toast = window.findChild(QObject, "toast")
    assert toast.property("message") == ("Added to Liked Songs" if was else "Removed from Liked Songs")  # (H undid the click)
    shell.setUiValue("barLike", "0")
    try:
        qapp.processEvents()
        assert not heart.property("visible")
    finally:
        shell.setUiValue("barLike", "1")
    qapp.processEvents()
    assert heart.property("visible")
    assert not [w for w in warnings if "NowPlayingBar" in w or "MiniPlayer" in w], warnings[:3]


def test_stop_after_this_song_from_the_menu_or_with_e(qapp, app_window, tmp_path):
    """#166: the player bar's ⋯ menu has Stop after this song (ticked while it's set), E does the same from
    anywhere and says which."""
    from conftest import wait_for
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    player = objects["player"]
    from audio import encode

    songs = [encode(tmp_path / f"s{i}.flac", "flac", seconds=3, title=f"Song {i}") for i in range(2)]
    player.playList([{"id": 90 + i, "path": str(s), "title": f"Song {i}", "artist": "A", "album": "B", "duration": 3}
                     for i, s in enumerate(songs)], 0)
    assert wait_for(lambda: player.hasTrack)
    player.pause()
    try:
        item = window.findChild(QObject, "stopAfterSong")
        assert item is not None and not item.property("checked")
        item.setProperty("checked", True)
        QMetaObject.invokeMethod(item, "triggered")
        assert wait_for(lambda: player.sleepAfterTrack) and item.property("checked")
        window.requestActivate()
        window.contentItem().forceActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_E)
        assert wait_for(lambda: not player.sleepAfterTrack)
        assert window.findChild(QObject, "toast").property("message") == "Plays on after this song"
        QTest.keyClick(window, Qt.Key.Key_E)
        assert wait_for(lambda: player.sleepAfterTrack)
        assert window.findChild(QObject, "toast").property("message") == "Stops after this song"
    finally:
        player.setSleepAfterTrack(False)
    assert not [w for w in warnings if "PlaybackMenu" in w], warnings[:3]


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
def test_middle_click_scrolls_a_list_by_moving_the_mouse(qapp, app_window):
    """#165: a middle click on a list starts autoscroll: the pointer below the click scrolls it down, any click
    stops it. Settings → Appearance can switch it off."""
    from conftest import wait_for
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    shell = objects["shell"]
    window.resize(1100, 500)
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "songs"))
    wait_for(lambda: False, timeout=0.5)
    auto = window.findChild(QObject, "autoScroll")
    view = QMetaObject.invokeMethod(auto, "scrollableAt", Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant"),
                                    Q_ARG("QVariant", window.contentItem()), Q_ARG("QVariant", 600), Q_ARG("QVariant", 300))
    assert view is not None
    QTest.mouseClick(window, Qt.MouseButton.MiddleButton, Qt.KeyboardModifier.NoModifier, QPoint(600, 300))
    assert wait_for(lambda: auto.property("active"))
    start = view.property("contentY")
    QTest.mouseMove(window, QPoint(600, 420))
    assert wait_for(lambda: view.property("contentY") > start + 5)
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(600, 420))
    assert wait_for(lambda: not auto.property("active"))
    shell.setUiValue("middleAutoscroll", "0")
    try:
        QTest.mouseClick(window, Qt.MouseButton.MiddleButton, Qt.KeyboardModifier.NoModifier, QPoint(600, 300))
        wait_for(lambda: False, timeout=0.2)
        assert not auto.property("active")
    finally:
        shell.setUiValue("middleAutoscroll", "1")
    assert not [w for w in warnings if "AutoScroll" in w], warnings[:3]


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
def test_lists_are_found_where_they_were_left_after_a_restart(qapp, app_window):
    """#164: the main lists keep where they were scrolled, between pages and (saved in the settings) after a
    restart; a page coming back keeps trying until its list is long enough to get there."""
    from conftest import wait_for

    window, objects, warnings = app_window
    shell = objects["shell"]
    stack = window.findChild(QObject, "pageStack")

    def flick():
        return QMetaObject.invokeMethod(window, "flickOf", Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant"),
                                        Q_ARG("QVariant", stack.property("currentItem")), Q_ARG("QVariant", 0))
    window.resize(1100, 400)
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "songs"))
    wait_for(lambda: False, timeout=0.5)
    assert flick() is not None
    flick().setProperty("contentY", 60)
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "albums"))
    assert wait_for(lambda: json.loads(shell.scrollPositions()).get("songs") == 60)
    # a restart: what was saved is read back, and Songs opens where it was
    window.setProperty("scrollMemory", {})
    QMetaObject.invokeMethod(window, "loadScroll")
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "songs"))
    assert wait_for(lambda: flick() is not None and abs(flick().property("contentY") - 60) < 1)
    shell.setUiValue("keepScroll", "0")
    try:
        shell.saveScrollPositions("{}")
        QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "albums"))
        wait_for(lambda: False, timeout=0.3)
        assert shell.scrollPositions() == "{}"  # switched off: nothing kept for next time
    finally:
        shell.setUiValue("keepScroll", "1")
    assert not [w for w in warnings if "main.qml" in w], warnings[:3]


@pytest.mark.parametrize("app_window", ["varied"], indirect=True)
def test_a_letter_rail_beside_a_long_list_jumps_to_a_letter(qapp, app_window):
    """Songs in title order: an A–Z rail beside the list (in a gutter of its own) jumps to where a letter
    starts; sorted another way, or switched off in Settings → Appearance, it's gone."""
    from conftest import wait_for
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    window, objects, warnings = app_window
    shell, library = objects["shell"], objects["library"]
    window.resize(1100, 420)
    # a long list in title order, a song for every few letters
    base = library.songs.get(0)
    library.songs.set_items([dict(base, path=f"/x/{c}{i}.flac", title=f"{c}ong {i}") for c in "ACEGJMPSVY" for i in range(8)])
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "songs"))
    assert wait_for(lambda: "letterRail" in visible_names(window, "letterRail"))
    rail = find_item(window, "letterRail")
    marks = plain(rail.property("marks"))
    assert len(marks) > 2 and marks == plain(library.songs.letterIndex("title"))
    last = marks[-1]
    # a click at the bottom of the rail: the last letter's first song at the top of the list
    pos = rail.mapToScene(QPointF(rail.property("width") / 2, rail.property("height") - 2))
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(int(pos.x()), int(pos.y())))
    view = rail.property("view")
    assert wait_for(lambda: view.property("contentY") > 0)
    assert rail.property("current") == last["letter"]
    shell.setUiValue("letterRail", "0")
    try:
        assert wait_for(lambda: "letterRail" not in visible_names(window, "letterRail"))
    finally:
        shell.setUiValue("letterRail", "1")
    library.setSongSort("artist")
    try:
        assert wait_for(lambda: "letterRail" not in visible_names(window, "letterRail"))
    finally:
        library.setSongSort("title")
    assert not [w for w in warnings if "LetterRail" in w], warnings[:3]


def test_home_cards_have_their_menus_and_the_headless_sections_a_button(qapp, app_window):
    """A playlist card's right-click brings Play, Shuffle and Open; the random album, listening card and facts
    have a ⋯ (shown while pointed at) for their section's menu."""
    from conftest import wait_for

    window, objects, warnings = app_window
    user_lib = objects["userLib"]
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "home"))
    stack = window.findChild(QObject, "pageStack")
    wait_for(lambda: False, timeout=0.5)
    page = stack.property("currentItem")
    played = []
    real = user_lib._play
    user_lib._play = lambda tracks, index=0: played.append(len(tracks))
    try:
        menu = page.findChild(QObject, "homePlaylistMenu")
        assert menu is not None
        pls = plain(user_lib.home).get("playlists") or []
        if pls:
            menu.setProperty("playlist", pls[0])
            QMetaObject.invokeMethod(menu, "popup")
            assert wait_for(lambda: menu.property("visible"))
            QMetaObject.invokeMethod(menu, "close")
            user_lib.playPlaylistById(pls[0]["id"], False)
            assert wait_for(lambda: played)  # (read on the worker, then played)
    finally:
        user_lib._play = real
    for name in ("random", "listening", "facts"):
        assert find_item(window, "homeSectionMenu_" + name) is not None, name
    page = None
    assert not [w for w in warnings if "HomePage" in w], warnings[:3]


def test_organize_files_previews_moves_and_undoes(qapp, app_window, tmp_path):
    """Library health → Organize files…: a preview of every move first; Move moves them (the library following),
    and Undo puts them back."""
    from conftest import wait_for

    window, objects, warnings = app_window
    editor, library = objects["metaEditor"], objects["library"]
    # the seeded songs as files, somewhere untidy
    for t in library.allTracks():
        p = t["path"]
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(b"x")
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "health"))
    assert wait_for(lambda: "organizeFilesButton" in visible_names(window, "organizeFilesButton"))
    QMetaObject.invokeMethod(find_item(window, "organizeFilesButton"), "clicked")
    dlg = window.findChild(QObject, "organizeDialog")
    assert wait_for(lambda: dlg.property("opened"))
    assert wait_for(lambda: (plain(editor.organizePlan) or {}).get("count") == 8)
    first = plain(editor.organizePlan)["moves"][0]
    assert first["to"].startswith("Aurora Vale/Northern Lights/01 Song 00") or first["to"].startswith("Blue Harbor/")
    old = library.allTracks()[0]["path"]
    editor.changed.connect(library.reload)  # (as the app does)
    editor.organize()
    assert wait_for(lambda: not editor.organizeBusy and editor.organizeCanUndo, timeout=10)
    assert not os.path.exists(old)
    assert wait_for(lambda: all(os.path.exists(t["path"]) for t in library.allTracks()) and library.trackCount == 8)
    editor.undoOrganize()
    assert wait_for(lambda: not editor.organizeBusy and not editor.organizeCanUndo, timeout=10)
    assert os.path.exists(old)
    QMetaObject.invokeMethod(dlg, "close")
    editor.changed.disconnect(library.reload)
    assert not [w for w in warnings if "OrganizeDialog" in w or "HealthPage" in w], warnings[:3]


def test_merge_duplicates_review(qapp, app_window):
    """Library health → probable duplicates → Review and merge…: each set's copies with the best one staying; a
    click on another keeps that one; Merge sends what was chosen."""
    from conftest import wait_for

    window, objects, warnings = app_window
    library = objects["library"]
    dlg = window.findChild(QObject, "mergeDuplicatesDialog")
    if dlg is None:
        QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "health"))
        assert wait_for(lambda: window.findChild(QObject, "mergeDuplicatesDialog") is not None)
        dlg = window.findChild(QObject, "mergeDuplicatesDialog")
    sent = []
    copy = {"title": "Song", "artist": "Band", "album": "", "bitrate": 0, "sampleRate": 0, "bits": 0, "liked": False,
            "plays": 0, "remote": False, "cue": False}
    first, second = [t["path"] for t in library.allTracks()[:2]]
    groups = [{"copies": [dict(copy, path=first, format="FLAC", bits=24, sampleRate=96000),
                          dict(copy, path=second, format="MP3", bitrate=320, liked=True, plays=3)]}]
    QMetaObject.invokeMethod(dlg, "open")
    assert wait_for(lambda: dlg.property("opened") and not dlg.property("loading"))  # (the library's own answer)
    library.duplicateGroupsLoaded.emit(groups)
    assert wait_for(lambda: dlg.property("merging") == 1 and dlg.property("dropping") == 1)
    lst = window.findChild(QObject, "duplicatesList")
    assert lst.property("count") == 1
    def copies():  # (the dialog is on the overlay, outside the window's content)
        return set(plain(QMetaObject.invokeMethod(window, "visibleNames", Qt.ConnectionType.DirectConnection,
                                                  Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", "dupCopy0_"),
                                                  Q_ARG("QVariant", lst))) or [])

    assert wait_for(lambda: copies() == {"dupCopy0_0_kept", "dupCopy0_1"})
    # keep the MP3 instead (as a click on it does)
    QMetaObject.invokeMethod(lst.property("model"), "setProperty", Q_ARG(int, 0), Q_ARG(str, "keep"), Q_ARG("QVariant", 1))
    assert wait_for(lambda: copies() == {"dupCopy0_0", "dupCopy0_1_kept"})
    library.albumsRemoved.connect(sent.append)
    before = library.trackCount
    merge = window.findChild(QObject, "duplicatesMerge")
    assert merge is not None and merge.property("enabled")
    QMetaObject.invokeMethod(merge, "clicked")
    assert wait_for(lambda: sent and library.trackCount == before - 1)
    assert sent[0]["kind"] == "merged" and sent[0]["merged"] == 1 and sent[0]["paths"] == [first]
    paths = {t["path"] for t in library.allTracks()}
    assert second in paths and first not in paths
    assert not [w for w in warnings if "DuplicatesDialog" in w]


def test_tidy_up_lists_the_steps_with_what_each_found(qapp, app_window):
    """Library health → Tidy up…: identify, fill in tags, merge duplicates, organize; each offers what it found,
    and identifying asks to be set up first while it's switched off."""
    from conftest import wait_for

    window, objects, warnings = app_window
    library = objects["library"]
    checked = []
    library.healthChanged.connect(lambda: checked.append(library.health.get("loading")))
    QMetaObject.invokeMethod(window, "go", Q_ARG("QVariant", "health"))
    assert wait_for(lambda: window.findChild(QObject, "tidyDialog") is not None)
    # the page checks the library once it's open: what that finds would replace what's set here, so it's let
    # finish first (on a slow machine it can end well after the page is there)
    assert wait_for(lambda: False in checked and not library.health["loading"])
    library._health = {"checks": [
        {"id": "identify", "title": "", "detail": "", "kind": "track", "count": 3, "items": []},
        {"id": "year", "title": "", "detail": "", "kind": "album", "count": 2, "items": []},
        {"id": "duplicates", "title": "", "detail": "", "kind": "track", "count": 4, "extra": 2, "items": []}],
        "issues": 9, "score": 80}
    library.healthChanged.emit()
    dlg = window.findChild(QObject, "tidyDialog")
    QMetaObject.invokeMethod(dlg, "open")
    assert wait_for(lambda: dlg.property("opened"))
    try:
        def names(prefix):
            return set(plain(QMetaObject.invokeMethod(window, "visibleNames", Qt.ConnectionType.DirectConnection,
                                                      Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", prefix),
                                                      Q_ARG("QVariant", dlg.property("contentItem")))) or [])

        def text(name):
            item = QMetaObject.invokeMethod(window, "findItem", Qt.ConnectionType.DirectConnection, Q_RETURN_ARG("QVariant"),
                                            Q_ARG("QVariant", name), Q_ARG("QVariant", dlg.property("contentItem")))
            return item.property("text")

        # identifying waits for Hallucinate's own AcoustID key: without one, its step isn't there
        assert wait_for(lambda: names("tidy") == {"tidy_year", "tidyStep2", "tidyStep3"})
        assert text("tidy_year") == "Find years for 2 albums" and text("tidyStep2") == "Review and merge…  (2)"
        from hallucinate.core import acoustid
        try:
            acoustid.APP_KEY = "built-in"
            objects["sources"].changed.emit()
            assert wait_for(lambda: names("tidy") == {"tidy_identify", "tidy_year", "tidyStep3", "tidyStep4"})
            assert text("tidy_identify") == "Set up…"  # (off until switched on)
        finally:
            acoustid.APP_KEY = ""
            objects["sources"].changed.emit()
    finally:
        QMetaObject.invokeMethod(dlg, "close")  # (a dialog left open as the window goes can take the process down)
        qapp.processEvents()
    assert not [w for w in warnings if "TidyDialog" in w]


def test_left_out_folders_long_files_and_the_loop_in_the_window(qapp, app_window, tmp_path):
    """Settings lists the folders left out (Let back in) and has the long-files switch; a folder's menu can leave
    it out, but not a music folder itself; the playback menu's loop is there, disabled with nothing to loop."""
    from conftest import wait_for

    window, objects, warnings = app_window
    library, player = objects["library"], objects["player"]
    root, inner = str(tmp_path / "music"), str(tmp_path / "music" / "memos")
    library._db.add_folder(root)
    library._db.exclude_folder(inner)
    library.foldersChanged.emit()
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    qapp.processEvents()
    try:
        assert find_item(window, "resumeLongFiles").property("checked")
        assert find_item(window, "excludedHeading").property("text") == "Left out of the library:"
        assert wait_for(lambda: find_item(window, "excludedFolder") is not None)
        assert find_item(window, "excludeFolderButton").property("visible")

        menu = window.findChild(QObject, "collectionMenu")
        QMetaObject.invokeMethod(menu, "showFolder", Q_ARG("QVariant", str(tmp_path / "music" / "rock")),
                                 Q_ARG("QVariant", "rock"))
        assert wait_for(lambda: menu.property("opened"), timeout=3)
        assert menu.findChild(QObject, "collectionExclude").property("visible")
        QMetaObject.invokeMethod(menu, "close")
        assert wait_for(lambda: not menu.property("visible"), timeout=3)
        QMetaObject.invokeMethod(menu, "showFolder", Q_ARG("QVariant", root), Q_ARG("QVariant", "music"))
        assert wait_for(lambda: menu.property("opened"), timeout=3)
        assert not menu.findChild(QObject, "collectionExclude").property("visible")
        QMetaObject.invokeMethod(menu, "close")
        qapp.processEvents()

        loop = window.findChild(QObject, "loopItem")
        assert loop is not None and not loop.property("enabled") and not player.canLoop
    finally:
        library._db.include_folder(inner)
        library._db.forget_folder(root)
        library.foldersChanged.emit()
    assert not warnings, warnings[:3]


def test_balance_mono_tags_from_names_and_a_smooth_order_in_the_window(qapp, app_window):
    """Settings → Sound has the balance and mono; the tag editor opens Tags from file names, whose preview reads
    the seeded songs' names; the queue and a playlist offer a smooth order while Sounds like this is on."""
    from conftest import wait_for

    window, objects, warnings = app_window
    player, editor, library = objects["player"], objects["metaEditor"], objects["library"]
    QMetaObject.invokeMethod(window, "go", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", "settings"))
    qapp.processEvents()
    try:
        assert find_item(window, "balance") is not None and find_item(window, "monoSound") is not None
        player.setBalance(-30)
        qapp.processEvents()
        assert find_item(window, "balanceEven").property("visible")
        player.setBalance(0)

        paths = [t["path"] for t in library.allTracks()][:3]
        tag_editor = window.findChild(QObject, "tagEditor")
        QMetaObject.invokeMethod(tag_editor, "editTracks", Q_ARG("QVariant", paths))
        assert wait_for(lambda: tag_editor.property("opened"))
        button = tag_editor.findChild(QObject, "tagsFromNames")
        assert button is not None
        QMetaObject.invokeMethod(button, "clicked")
        dlg = window.findChild(QObject, "nameTagsDialog")
        assert wait_for(lambda: dlg.property("opened")) and wait_for(lambda: not tag_editor.property("visible"))
        field = dlg.findChild(QObject, "nameTagsPattern")
        field.setProperty("text", "{title}")
        dlg.setProperty("pattern", "{title}")
        assert wait_for(lambda: not editor.nameTagsPreviewing and "count" in editor.nameTagsPlan, timeout=5)
        assert not editor.nameTagsPlan.get("error")
        dlg.setProperty("pattern", "{nonsense}")
        assert wait_for(lambda: "{nonsense}" in (editor.nameTagsPlan.get("error") or ""), timeout=5)
        QMetaObject.invokeMethod(dlg, "close")
        assert wait_for(lambda: not dlg.property("visible"))
    finally:
        player.setBalance(0)
    assert not warnings, warnings[:3]
