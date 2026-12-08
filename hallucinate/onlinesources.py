"""Where genres and artist bios come from: MusicBrainz and Wikipedia (nothing to set up), Discogs (a personal
access token, kept in the system keyring) and Last.fm (the API key set up for scrobbling). And Ticketmaster's key,
for Discover's concerts nearby (also yours, also kept in the keyring)."""
import logging
import threading

import keyring
from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from . import keyringwait
from .core import lastfm, net
from .core.i18n import fill, translate

logger = logging.getLogger(__name__)
KEYRING_SERVICE = "Hallucinate Discogs"
TICKETMASTER_SERVICE = "Hallucinate Ticketmaster"
BIO_SOURCES = ("Wikipedia", "Last.fm", "Discogs")


def usable_lastfm_key(key):
    """The Last.fm key the lookups may use: none while Last.fm turns the key down, or says its lookups need Pro
    (since 1 December 2026), so they go to the free sources."""
    return (key or "") if lastfm.usable_for_lookups() else ""


class OnlineSources(QObject):
    changed = Signal()
    _keyring_late = Signal(object)
    _checked = Signal(str, str, str)  # token, user, error
    _stored = Signal(str)  # a keyring write finished: "" or what went wrong
    _tm_late = Signal(object)
    _tm_checked = Signal(str, str)  # key, error ("bad": not accepted)
    _pro_flag = Signal(bool)  # (from any thread) Last.fm's lookups need Pro, or no longer do

    def __init__(self, lastfm_key=None, parent=None):
        super().__init__(parent)
        raw = lastfm_key or (lambda: "")
        self._lastfm_key = lambda: usable_lastfm_key(raw())
        self._settings = QSettings("hallucinate", "hallucinate")
        # Last.fm said its lookups need Pro for this key: remembered, so a restart doesn't ask again (and store
        # nothing found) before the free sources are used; a new key or Try again clears it
        if self._settings.value("lastfm/lookupsNeedPro", False, bool):
            lastfm.set_lookups_need_pro(True)
        self._pro_flag.connect(self._on_pro_flag)
        lastfm._listeners.append(self._pro_flag.emit)
        self._token, self._user = "", ""
        self._status, self._busy = "", False
        self._loaded = threading.Event()
        self._acted = False  # you connected or disconnected: a late keyring answer mustn't undo it
        self._keyring_late.connect(self._apply_keyring)
        self._checked.connect(self._on_checked)
        self._stored.connect(self._on_stored)
        # A keyring that doesn't answer is waited for in the background (see keyringwait)
        got = keyringwait.read(lambda k: keyring.get_password(KEYRING_SERVICE, k), ("token", "user"),
                               late=self._keyring_late.emit)
        if got is not None:
            self._apply_keyring(got)
        self._tm_key, self._tm_status, self._tm_busy, self._tm_acted = "", "", False, False
        self._tm_loaded = threading.Event()
        self._tm_late.connect(self._apply_tm)
        self._tm_checked.connect(self._on_tm_checked)
        got = keyringwait.read(lambda k: keyring.get_password(TICKETMASTER_SERVICE, k), ("key",),
                               late=self._tm_late.emit)
        if got is not None:
            self._apply_tm(got)

    @Slot(object)
    def _apply_tm(self, got):
        if not self._tm_acted:
            self._tm_key = got["values"].get("key", "") or self._tm_key
        if got["error"]:
            logger.info("Ticketmaster key unavailable: %s", got["error"])
        self._tm_loaded.set()
        self.changed.emit()

    @Slot(object)
    def _apply_keyring(self, got):
        if not self._acted:
            self._token = got["values"].get("token", "") or self._token
            self._user = got["values"].get("user", "") or self._user
        if got["error"]:
            logger.info("Discogs token unavailable: %s", got["error"])
        self._loaded.set()
        self.changed.emit()

    # --- what QML shows ---------------------------------------------------------------------------------
    @Slot(bool)
    def _on_pro_flag(self, on):
        self._settings.setValue("lastfm/lookupsNeedPro", bool(on))
        self.changed.emit()

    def shutdown(self):
        try:
            lastfm._listeners.remove(self._pro_flag.emit)
        except ValueError:
            pass

    @Property(bool, notify=changed)
    def discogsConnected(self):
        return bool(self._token)

    @Property(str, notify=changed)
    def discogsUser(self):
        return self._user

    @Property(str, notify=changed)
    def discogsStatus(self):
        return self._status

    @Property(bool, notify=changed)
    def discogsBusy(self):
        return self._busy

    @Property(bool, notify=changed)
    def lastfmAvailable(self):
        return bool(self._lastfm_key())

    @Slot()
    def lastfmChanged(self):
        self.changed.emit()

    def _flag(self, key, default=True):
        return self._settings.value(f"sources/{key}", default, bool)

    def _set_flag(self, key, on):
        self._settings.setValue(f"sources/{key}", bool(on))
        self.changed.emit()

    @Property(bool, notify=changed)
    def genresFromDiscogs(self):
        return self._flag("genreDiscogs")

    @Slot(bool)
    def setGenresFromDiscogs(self, on):
        self._set_flag("genreDiscogs", on)

    @Property(bool, notify=changed)
    def genresFromLastfm(self):
        return self._flag("genreLastfm")

    @Slot(bool)
    def setGenresFromLastfm(self, on):
        self._set_flag("genreLastfm", on)

    @Property(bool, notify=changed)
    def fetchBios(self):
        """Look up an artist's bio when their page opens (one you wrote yourself is always shown instead)."""
        return self._flag("fetchBios", False)  # off until you switch it on

    @Slot(bool)
    def setFetchBios(self, on):
        self._set_flag("fetchBios", on)

    @Property(bool, notify=changed)
    def fetchSimilar(self):
        """Look up similar artists when an artist's page opens (ListenBrainz, else Last.fm with a key)."""
        return self._flag("fetchSimilar", False)  # off until you switch it on

    @Slot(bool)
    def setFetchSimilar(self, on):
        self._set_flag("fetchSimilar", on)

    @Property(bool, notify=changed)
    def acoustid(self):
        """Identify songs by their sound with AcoustID (Library health, a song's menu): off until switched on."""
        return self._flag("acoustid", False)

    @Slot(bool)
    def setAcoustid(self, on):
        self._set_flag("acoustid", on)

    @Property(str, notify=changed)
    def acoustidKey(self):
        """An AcoustID application key of your own, if Hallucinate's isn't built in (or is turned down)."""
        return str(self._settings.value("sources/acoustidKey", "") or "")

    @Slot(str)
    def setAcoustidKey(self, key):
        self._settings.setValue("sources/acoustidKey", "".join(str(key or "").split()))
        self.changed.emit()

    @Property(bool, notify=changed)
    def acoustidBuiltIn(self):
        """Whether this copy of Hallucinate comes with an AcoustID key (then one of your own is optional)."""
        from .core import acoustid
        return bool(acoustid.APP_KEY)

    @Property(str, notify=changed)
    def bioSource(self):
        """Where bios come from: "" (the first that has one: Wikipedia, then Last.fm, then Discogs) or only one."""
        value = str(self._settings.value("sources/bio", "") or "")
        return value if value in BIO_SOURCES else ""

    @Slot(str)
    def setBioSource(self, source):
        self._settings.setValue("sources/bio", source if source in BIO_SOURCES else "")
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def bioSources(self):
        """[{name, ready}] — Last.fm and Discogs need setting up first."""
        return [{"name": "Wikipedia", "ready": True},
                {"name": "Last.fm", "ready": bool(self._lastfm_key())},
                {"name": "Discogs", "ready": bool(self._token)}]

    # --- Discogs token ----------------------------------------------------------------------------------
    @Slot(str)
    def connectDiscogs(self, token):
        token = (token or "").strip()
        if not token or self._busy:
            return
        if net.is_offline():
            self._status = translate("Sources", "Offline mode is on, so the token can't be checked")
            self.changed.emit()
            return
        self._busy, self._status = True, translate("Sources", "Checking the token…")
        self.changed.emit()

        def check():
            from .core import discogs

            try:
                user = discogs.identity(token)
                self._checked.emit(token, user or "", "")
            except (OSError, ValueError, KeyError) as exc:
                self._checked.emit(token, "", net.describe(exc))

        threading.Thread(target=check, name="discogs-token", daemon=True).start()

    @Slot(str, str, str)
    def _on_checked(self, token, user, error):
        self._busy = False
        if error:
            self._status = (translate("Sources", "Discogs didn't accept that token") if "login" in error
                            else fill(translate("Sources", "Couldn't check the token: %1"), error))
            self.changed.emit()
            return
        self._acted = True
        self._token, self._user = token, user
        self._status = fill(translate("Sources", "Connected as %1"), user) if user else translate("Sources", "Connected")
        self.changed.emit()
        self._store(lambda: (keyring.set_password(KEYRING_SERVICE, "token", token),
                             keyring.set_password(KEYRING_SERVICE, "user", user)))

    @Slot()
    def forgetDiscogs(self):
        self._acted = True
        self._token, self._user, self._status = "", "", translate("Sources", "Disconnected from Discogs")
        self.changed.emit()

        def forget():
            for key in ("token", "user"):
                if keyring.get_password(KEYRING_SERVICE, key):
                    keyring.delete_password(KEYRING_SERVICE, key)

        self._store(forget)

    def _store(self, fn, tm=False):
        """Keyring writes on a thread of their own: a locked keyring mustn't freeze the window."""
        def run():
            failed = keyringwait.call(fn)
            self._stored.emit(f"{'tm' if tm else 'discogs'}:{failed}" if failed else "")

        threading.Thread(target=run, name="discogs-keyring", daemon=True).start()

    @Slot(str)
    def _on_stored(self, failed):
        if failed:
            which, _, why = failed.partition(":")
            note = " " + fill(translate("Sources", "(the system keyring couldn't be updated: %1)"), why)
            if which == "tm":
                self._tm_status += note
            else:
                self._status += note
            self.changed.emit()

    # --- Ticketmaster key (concerts nearby) ---------------------------------------------------------------
    @Property(bool, notify=changed)
    def ticketmasterConnected(self):
        return bool(self._tm_key)

    @Property(str, notify=changed)
    def ticketmasterStatus(self):
        return self._tm_status

    @Property(bool, notify=changed)
    def ticketmasterBusy(self):
        return self._tm_busy

    @Slot(str)
    def connectTicketmaster(self, key):
        key = (key or "").strip()
        if not key or self._tm_busy:
            return
        if net.is_offline():
            self._tm_status = translate("Sources", "Offline mode is on, so the key can't be checked")
            self.changed.emit()
            return
        self._tm_busy, self._tm_status = True, translate("Sources", "Checking the key…")
        self.changed.emit()

        def check():
            from .core import concerts

            try:
                concerts.check_key(key)
                self._tm_checked.emit(key, "")
            except concerts.BadKey:
                self._tm_checked.emit(key, "bad")
            except (OSError, ValueError) as exc:
                self._tm_checked.emit(key, net.describe(exc))

        threading.Thread(target=check, name="ticketmaster-key", daemon=True).start()

    @Slot(str, str)
    def _on_tm_checked(self, key, error):
        self._tm_busy = False
        if error:
            self._tm_status = (translate("Sources", "Ticketmaster didn't accept that key") if error == "bad"
                               else fill(translate("Sources", "Couldn't check the key: %1"), error))
            self.changed.emit()
            return
        self._tm_acted = True
        self._tm_key, self._tm_status = key, translate("Sources", "Connected")
        self.changed.emit()
        self._store(lambda: keyring.set_password(TICKETMASTER_SERVICE, "key", key), tm=True)

    @Slot()
    def forgetTicketmaster(self):
        self._tm_acted = True
        self._tm_key, self._tm_status = "", translate("Sources", "The key is forgotten")
        self.changed.emit()

        def forget():
            if keyring.get_password(TICKETMASTER_SERVICE, "key"):
                keyring.delete_password(TICKETMASTER_SERVICE, "key")

        self._store(forget, tm=True)

    # --- for the lookups (any thread) -------------------------------------------------------------------
    def ticketmaster_key(self, wait=3.0):
        self._tm_loaded.wait(wait)
        return self._tm_key

    def discogs_token(self, wait=3.0):
        self._loaded.wait(wait)
        return self._token

    def lastfm_key(self):
        return self._lastfm_key() or ""

    def genre_sources(self):
        use = ["MusicBrainz"]
        if self.genresFromDiscogs:
            use.append("Discogs")
        if self.genresFromLastfm:
            use.append("Last.fm")
        return tuple(use)
