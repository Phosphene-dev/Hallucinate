import gc
import os
import struct
import sys
import tempfile
import wave

sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Keep QSettings (volume etc.) out of the real user config.
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="mp-test-config-")

import pytest
from mutagen.id3 import APIC, ID3, TALB, TIT2, TPE1, TPE2, TRCK
from mutagen.wave import WAVE

from hallucinate.core.db import Database
from hallucinate.core.scanner import Scanner

# a real 1x1 PNG, ending in its IEND chunk (a cover that stops short is passed over by the scanner)
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
       b"\x00\x00\x00\x0cIDATx\x9cc\xe8\xaf\xfe\x0f\x00\x03\xa6\x02\n\xab\x10\xed\xc7\x00\x00\x00\x00IEND\xaeB`\x82")


def make_mp3(path, title=None, artist=None, album=None, album_artist=None, track=None, art=None):
    frame = b"\xff\xfb\x90\x00" + b"\x00" * 413  # MPEG1 L3 128kbps 44.1kHz
    with open(path, "wb") as f:
        f.write(frame * 40)
    tags = ID3()
    if title:
        tags.add(TIT2(encoding=3, text=title))
    if artist:
        tags.add(TPE1(encoding=3, text=artist))
    if album:
        tags.add(TALB(encoding=3, text=album))
    if album_artist:
        tags.add(TPE2(encoding=3, text=album_artist))
    if track:
        tags.add(TRCK(encoding=3, text=track))
    if art:
        tags.add(APIC(encoding=3, mime="image/png", type=3, desc="", data=art))
    if len(tags):
        tags.save(path)


def make_wav(path, title, artist, album):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(struct.pack("<h", 0) * 4000)
    f = WAVE(str(path))
    f.add_tags()
    f.tags.add(TIT2(encoding=3, text=title))
    f.tags.add(TPE1(encoding=3, text=artist))
    f.tags.add(TALB(encoding=3, text=album))
    f.save()


@pytest.fixture
def music(tmp_path):
    root = tmp_path / "Music"
    a = root / "Aurora Vale" / "Northern Lights"
    b = root / "Blue Harbor" / "Tidal"
    a.mkdir(parents=True)
    b.mkdir(parents=True)
    make_mp3(a / "01.mp3", "Echoes of Dawn", "Aurora Vale", "Northern Lights", "Aurora Vale", "1/2", art=PNG)
    make_mp3(a / "02.mp3", "Midnight Rain", "Aurora Vale", "Northern Lights", "Aurora Vale", "2/2")
    make_wav(b / "01.wav", "Café Noir", "Blue Harbor", "Tidal")
    make_mp3(root / "loose.mp3")
    (root / "junk.mp3").write_text("not audio")
    (root / "notes.txt").write_text("hi")
    return root


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "lib.db")
    yield d
    d.close()


@pytest.fixture
def scan(db, tmp_path):
    art = tmp_path / "art"
    art.mkdir()

    def run(folder):
        return Scanner(db, art).scan([str(folder)])

    return run


def touch_newer(path):
    st = os.stat(path)
    os.utime(path, (st.st_atime, st.st_mtime + 10))


@pytest.fixture(scope="session")
def qapp():
    pytest.importorskip("PySide6.QtMultimedia", exc_type=ImportError)
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtWidgets import QApplication

    QQuickWindow.setDefaultAlphaBuffer(True)  # as the app does (rounded window corners)
    app = QApplication.instance() or QApplication([])
    yield app


def wait_for(cond, timeout=8.0, step=20):
    """Spin the Qt event loop until cond() is truthy; returns its last value."""
    import time

    from PySide6.QtCore import QCoreApplication
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        v = cond()
        if v:
            return v
        # QTest.qWait keeps the GIL while it waits, starving worker threads; sleep() releases it.
        QCoreApplication.processEvents()
        time.sleep(step / 1000)
    return cond()


def pytest_unconfigure(config):
    # PySide6 on Python 3.11 can abort during interpreter finalization (GC of Qt-owned objects) after
    # all tests passed; exit directly with the real status once reporting is done.
    import sys

    status = getattr(config, "_exit_status", None)
    if status is not None and sys.version_info[:2] == (3, 11):
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(int(status))


def pytest_sessionfinish(session, exitstatus):
    session.config._exit_status = int(exitstatus)


_LEAKED_QOBJECTS = []
THREAD_GRACE_S = 2.0  # how long a test's threads get to finish once it's over


@pytest.fixture(autouse=True)
def _no_threads_left():
    """Fail the test that leaves a thread of its own running (a reader on a socket never closed, a search never
    stopped, a fake server). Left running, they turned up much later in another test's crash report, and some
    held on to objects of tests long gone."""
    import threading
    import time

    before = set(threading.enumerate())
    yield

    def left():
        return [t for t in threading.enumerate()
                if t not in before and t.is_alive() and not isinstance(t, threading._DummyThread)]  # (Qt's own)

    end = time.monotonic() + THREAD_GRACE_S
    while left() and time.monotonic() < end:
        time.sleep(0.02)
    names = sorted(t.name for t in left())
    if names:
        pytest.fail("Threads left running: " + ", ".join(names))


@pytest.fixture(autouse=True)
def _no_cyclic_qobjects():
    """Fail the test that leaves a QObject in a reference cycle.

    The cycle collector would otherwise destroy it later at an arbitrary point, often in the middle of an
    unrelated test with worker threads running, which crashed CI with segfaults. Leaked objects are kept
    alive here instead, since leaking is harmless but collecting them is not.

    What the test queued for deletion goes first: deleteLater outside an event loop otherwise waits for the next
    explicit flush, some tests on, which then frees it far from its engine and window, and a cycle it hid (an
    object kept alive by its C++ side) shows up in whichever test comes next."""
    yield
    import shiboken6
    from PySide6.QtCore import QCoreApplication, QEvent, QObject

    if QCoreApplication.instance() is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    gc.set_debug(gc.DEBUG_SAVEALL)
    try:
        gc.collect()
        # (only live ones: a wrapper whose C++ object is already deleted has nothing left to destroy)
        leaked = [o for o in gc.garbage if isinstance(o, QObject) and shiboken6.isValid(o)]
    finally:
        gc.set_debug(0)
        _LEAKED_QOBJECTS.extend(gc.garbage)
        gc.garbage.clear()
    if leaked:
        pytest.fail(
            "QObjects left in reference cycles: " + ", ".join(sorted({type(o).__name__ for o in leaked}))
        )


def release_qml(engine, *items):
    """Delete a test's QML items and engine now, and what deleting them queues.

    QML deletes with deleteLater, which tests (running processEvents outside any event loop) never carry out:
    a window's items, its Canvas textures and the like then waited for the next explicit flush, many tests on,
    and were freed long after their engine and window, by the ten thousand (a segfault in whichever test
    flushed, depending on what had reused the memory)."""
    from PySide6.QtCore import QCoreApplication, QEvent

    for item in items:
        item.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    engine.deleteLater()
    for _ in range(3):  # (each round can queue more: the engine, then its items, then their textures)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture(autouse=True)
def _crash_stacks_stay_on(request):
    """Keep a native crash's Python stacks going to the test output.

    crashlog.install (also run by in-process launches of the app) points faulthandler at its own file, and
    crashlog.finish turns it off; after either, a later segfault left nothing but exit code 139 in CI."""
    import faulthandler

    hook = sys.excepthook
    yield
    sys.excepthook = hook
    try:
        from _pytest.faulthandler import fault_handler_stderr_fd_key
        fd = request.config.stash[fault_handler_stderr_fd_key]
    except (ImportError, KeyError):
        fd = sys.__stderr__.fileno()
    faulthandler.enable(file=fd, all_threads=True)


@pytest.fixture(scope="session", autouse=True)
def _isolated_qsettings(tmp_path_factory):
    """Never let tests read or clear the developer's real QSettings."""
    from PySide6.QtCore import QSettings

    root = str(tmp_path_factory.mktemp("qsettings"))
    for scope in (QSettings.Scope.UserScope, QSettings.Scope.SystemScope):
        QSettings.setPath(QSettings.Format.NativeFormat, scope, root)
        QSettings.setPath(QSettings.Format.IniFormat, scope, root)
    # The interface in English whatever the machine's language: tests read its text
    QSettings("hallucinate", "hallucinate").setValue("ui/language", "en")
    yield


@pytest.fixture(autouse=True)
def no_network_search(monkeypatch):
    """Tests never search the network for speakers or other computers: a real search ran for seconds on a thread,
    past the end of the test whose page started it. What a search finds is up to each test (Casting.discover,
    Handoff.search_fn)."""
    from hallucinate import cast, handoff

    monkeypatch.setattr(cast, "_discover", lambda *_a, **_k: [])
    monkeypatch.setattr(handoff, "search", lambda *_a, **_k: {})


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    """Tests never reach the internet (an artist page opened in a test would otherwise look up a bio): only
    servers on this computer answer; anything else fails as an unreachable server would."""
    import urllib.error
    import urllib.parse
    import urllib.request

    real = urllib.request.urlopen

    def local_only(request, *args, **kwargs):
        url = request.full_url if isinstance(request, urllib.request.Request) else str(request)
        host = (urllib.parse.urlsplit(url).hostname or "").lower()
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise urllib.error.URLError(OSError(f"tests don't go online ({host})"))
        return real(request, *args, **kwargs)

    monkeypatch.setattr(urllib.request, "urlopen", local_only)
