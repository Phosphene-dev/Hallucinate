"""Last.fm authentication, now-playing updates, and offline scrobble delivery."""
import hashlib
import json
import logging
import math
import os
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request

import keyring
from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from . import __version__, keyringwait
from .core import lastfm as lastfm_api
from .core import net
from .core.i18n import QT_TRANSLATE_NOOP, fill, translate
from .core.kinds import counts_for_scrobbling, scrobble_fields, track_kind

API_URL = "https://ws.audioscrobbler.com/2.0/"
AUTH_URL = "https://www.last.fm/api/auth/"
KEYRING_SERVICE = "Hallucinate Last.fm"
MAX_RETRY_SECONDS = 900
MAX_BATCH = 50  # scrobbles Last.fm takes in one track.scrobble
MIN_TRACK_MS = 30_000  # a track this short or shorter never counts (Last.fm's rule)
REPLAY_START_MS = 3_000  # back this close to the start after counting: the song is being heard again
REJECTED_KEPT = 50  # rejected scrobbles remembered (for Settings to show), newest last
# Last.fm's error codes: these mean the scrobble itself is wrong, and sending it again won't help...
REJECTED_ERRORS = {6, 13}  # invalid parameters, invalid method signature
SESSION_ERRORS = {9}  # ...and this one that the sign-in is no longer valid
DAILY_LIMIT = 5  # an ignored scrobble's code when the daily limit was reached: sent again later
IGNORED = {1: QT_TRANSLATE_NOOP("Scrobbling", "Last.fm ignored the artist"), 2: QT_TRANSLATE_NOOP("Scrobbling", "Last.fm ignored the track"), 3: QT_TRANSLATE_NOOP("Scrobbling", "the timestamp is too old"),
           4: QT_TRANSLATE_NOOP("Scrobbling", "the timestamp is too new"), DAILY_LIMIT: QT_TRANSLATE_NOOP("Scrobbling", "Last.fm's daily scrobble limit was reached")}
logger = logging.getLogger(__name__)


class LastFmError(RuntimeError):
    """Last.fm answered with an error; `code` is its error number (0 when it couldn't be reached)."""

    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


def _words(exc):
    """A network or parsing error in plain words (never the request, which holds the API key)."""
    if isinstance(exc, ValueError) and not isinstance(exc, OSError):
        return translate("Scrobbling", "its answer couldn't be read")
    return net.describe(exc)


def api_signature(params: dict, secret: str) -> str:
    payload = "".join(f"{key}{params[key]}" for key in sorted(params) if key not in {"format", "callback"})
    return hashlib.md5((payload + secret).encode("utf-8"), usedforsecurity=False).hexdigest()


def scrobble_threshold(duration_ms: int) -> int:
    """Last.fm's listen rule: half the duration, or four minutes, whichever is shorter."""
    return min(duration_ms // 2, 240_000) if duration_ms > 0 else 240_000


# When a song counts as listened to (Settings → Scrobbling & sharing, for Last.fm and ListenBrainz each): Last.fm's
# rule, a share of the song, or at its end
LISTEN_POINTS = ("rule", "25", "50", "75", "90", "end")


def listen_point(value):
    value = str(value)
    return value if value in LISTEN_POINTS else "rule"


def listen_threshold(track, duration_ms, point="rule"):
    """How long (ms) a track has to be heard to count, for Last.fm and ListenBrainz alike. By Last.fm's rule
    ("rule", the default): half of it or four minutes, whichever is shorter. Or a share of it ("25" … "90") or
    nearly all of it ("end": the last moment of a song can be lost in a gapless change). Never for a track of
    30 seconds or less, and a minute for a song on the radio (its length is unknown). 0 means it never counts."""
    if track_kind(track) == "station":
        return 60_000
    if 0 < duration_ms <= MIN_TRACK_MS:
        return 0
    point = listen_point(point)
    if point == "rule" or duration_ms <= 0:
        return scrobble_threshold(duration_ms)
    if point == "end":
        return max(duration_ms // 2, duration_ms - 3000)
    return duration_ms * int(point) // 100


def heard_ms(elapsed_s, advance_ms):
    """Listening time (ms) one tick of about a second adds: only when the position moved on about as far as the
    time that passed (a pause, a seek or a stall adds nothing)."""
    elapsed = max(0.0, min(elapsed_s, 2.0))
    return min(int(elapsed * 1000), 1500) if 0 < advance_ms <= elapsed * 2000 + 250 else 0


def scrobble_params(batch):
    """track.scrobble's fields for one scrobble, or for several as artist[0], track[0], artist[1]…"""
    if len(batch) == 1:
        return dict(batch[0])
    return {f"{key}[{i}]": value for i, item in enumerate(batch) for key, value in item.items()}


def scrobble_codes(result, count):
    """For each of the `count` scrobbles sent: 0 if Last.fm accepted it, else why it was ignored (its
    ignoredMessage code, -1 when it gave none). None when the answer doesn't say which were accepted."""
    block = result.get("scrobbles") if isinstance(result, dict) else None
    if not isinstance(block, dict):
        raise LastFmError(0, translate("Scrobbling", "Last.fm returned an invalid response"))
    try:
        accepted = int((block.get("@attr") or {}).get("accepted") or 0)
    except (TypeError, ValueError):
        accepted = 0
    items = block.get("scrobble")
    items = [items] if isinstance(items, dict) else items
    if not isinstance(items, list) or len(items) != count:
        if accepted == count:
            return [0] * count
        return [-1] if count == 1 else None
    codes = []
    for item in items:
        message = item.get("ignoredMessage") if isinstance(item, dict) else None
        try:
            codes.append(int((message or {}).get("code") or 0) if isinstance(message, dict) else 0)
        except (TypeError, ValueError):
            codes.append(-1)
    if accepted == 0 and not any(codes):
        return [-1] * count  # none accepted, and no reason given
    return codes


def api_request(method, params, api_key, api_secret, session_key=None, signed=True):
    fields = {"method": method, "api_key": api_key, **params}
    if session_key:
        fields["sk"] = session_key
    if signed:
        fields["api_sig"] = api_signature(fields, api_secret)
    fields["format"] = "json"
    req = Request(API_URL, data=urlencode(fields).encode("utf-8"), headers={
        "User-Agent": f"Hallucinate/{__version__}",
        "Content-Type": "application/x-www-form-urlencoded",
    })
    try:
        with net.urlopen(req, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Last.fm answers some errors (a bad session, bad parameters) with an HTTP error carrying its own code
        try:
            data = json.loads(exc.read().decode("utf-8"))
        except (OSError, ValueError, AttributeError):
            data = None
        if not (isinstance(data, dict) and "error" in data):
            raise LastFmError(0, fill(translate("Scrobbling", "Couldn't reach Last.fm: %1"), _words(exc))) from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise LastFmError(0, fill(translate("Scrobbling", "Couldn't reach Last.fm: %1"), _words(exc))) from exc
    if not isinstance(data, dict):
        raise LastFmError(0, translate("Scrobbling", "Last.fm returned an invalid response"))
    if "error" in data:
        try:
            code = int(data["error"])
        except (TypeError, ValueError):
            code = 0
        raise LastFmError(code, fill(translate("Scrobbling", "Last.fm error %1: %2"), data["error"], data.get("message") or translate("Scrobbling", "request rejected")))
    return data


def loved_tracks(api_key, api_secret, session_key, limit=5000):
    """(artist, title) of every track you've loved on Last.fm, newest first (up to `limit`)."""
    user = api_request("user.getInfo", {}, api_key, api_secret, session_key)["user"]["name"]
    out, page = [], 1
    while len(out) < limit:
        data = api_request("user.getLovedTracks", {"user": user, "limit": "200", "page": str(page)},
                           api_key, api_secret, session_key)
        block = data.get("lovedtracks", {})
        items = block.get("track", [])
        if isinstance(items, dict):
            items = [items]
        for t in items:
            artist = t.get("artist", {})
            out.append(((artist.get("name") if isinstance(artist, dict) else str(artist)) or "", t.get("name") or ""))
        pages = int(block.get("@attr", {}).get("totalPages", 1) or 1)
        if page >= pages or not items:
            break
        page += 1
    return out[:limit]


class LastFmScrobbler(QObject):
    statusChanged = Signal()
    connectionChanged = Signal()
    authorizationUrlChanged = Signal()
    pendingCountChanged = Signal()
    busyChanged = Signal()
    _jobFinished = Signal(str, object, str)
    syncChanged = Signal()
    lovesImported = Signal(object)  # [(artist, title)] loved on Last.fm, for the library to like
    deliveryChanged = Signal()  # rejectedCount, rejected or lastError changed
    keyRefusedChanged = Signal()  # Last.fm turned the key (or scrobbling with it) down, or took it again
    _loves_refused = Signal(str)  # (from the loves thread) what Last.fm said about the key: "pro" or "key"
    _loves_done = Signal(object)
    _keyring_late = Signal(object)
    _stored = Signal(str, object)  # a keyring write finished: (what went wrong or "", what to do next)

    def __init__(self, player, data_dir, parent=None):
        super().__init__(parent)
        self.player = player
        self._data_dir = Path(data_dir)
        self._queue_path = self._data_dir / "lastfm-scrobbles.json"
        self._api_key = os.environ.get("HALLUCINATE_LASTFM_API_KEY", "").strip()
        self._api_secret = os.environ.get("HALLUCINATE_LASTFM_API_SECRET", "").strip()
        self._session_key = ""
        self._auth_token = ""
        self._authorization_url = ""
        self._status = ""
        self._busy = False
        self._pending = []
        self._retry_at = 0.0
        self._retry_delay = 5.0
        self._pending_nowplaying = None
        self._sent_nowplaying_key = ""
        self._attempted_nowplaying_key = ""
        self._current_key = ""
        self._current_track = {}
        self._listened_ms = 0
        self._started_at = int(time.time())
        self._has_started_playback = False
        self._last_tick = time.monotonic()
        self._last_position = 0
        self._scrobbled_key = ""
        self._keyring_error = ""
        self._rejected = []  # [{artist, track, reason}] Last.fm refused for good, newest last
        self._rejected_count = 0
        self._last_error = ""
        self._single = False  # a batch was refused: send one at a time to find the scrobble at fault
        self._load_keyring()
        self._load_queue()

        self._jobFinished.connect(self._on_job_finished)
        self._stored.connect(self._on_stored)
        from PySide6.QtCore import QSettings

        self._qsettings = QSettings("hallucinate", "hallucinate")
        self._sync_loves = self._qsettings.value("lastfm/syncLoves", False, bool)
        self._listen_point = listen_point(self._qsettings.value("lastfm/scrobblePoint", "rule"))
        # "Scrobbling now" on the profile while a song plays (Last.fm's optional now-playing update)
        self._now_playing = self._qsettings.value("lastfm/nowPlaying", True, bool)
        self._loves_busy = False
        self._loves_done.connect(self._on_loves_done)
        # turned down before (see _refuse): not asked again by itself; Try again or a new key asks again
        self._refused = str(self._qsettings.value("lastfm/refused", "") or "")  # "", "key" or "pro"
        if self._refused not in ("key", "pro"):
            self._refused = ""
        if self._refused:  # (the key itself comes from the keyring later)
            lastfm_api.set_key_refused(self._refused == "key")
            self._retry_at = math.inf
        self._loves_need_pro = False  # Last.fm said loves need Pro: liking stays here (this session)
        self._loves_refused.connect(self._on_loves_refused)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self.player.trackChanged.connect(self._on_track_changed)
        self.player.stateChanged.connect(self._on_state_changed)
        self.player.seeked.connect(self._on_seeked)
        self._on_track_changed()

    def _load_keyring(self):

        self._keyring_late.connect(self._apply_keyring)
        got = keyringwait.read(lambda k: keyring.get_password(KEYRING_SERVICE, k),
                               ("api_key", "api_secret", "session"), late=self._keyring_late.emit)
        if got is None:
            self._set_status(translate("Scrobbling", "Waiting for the system keyring to unlock…"))
            return
        self._apply_keyring(got)

    @Slot(object)
    def _apply_keyring(self, got):
        if got["error"]:
            self._keyring_error = got["error"]
            logger.warning("Last.fm system keyring unavailable: %s", got["error"])
        values = got["values"]
        if not self._api_key:
            self._api_key = values.get("api_key", "")
        if not self._api_secret:
            self._api_secret = values.get("api_secret", "")
        self._session_key = values.get("session", "") or self._session_key
        self._set_status(self._initial_status())
        self.connectionChanged.emit()

    def _load_queue(self):
        try:
            data = json.loads(self._queue_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._pending = [
                    item for item in data
                    if isinstance(item, dict) and isinstance(item.get("track"), str)
                    and isinstance(item.get("artist"), str) and isinstance(item.get("timestamp"), int)
                ]
            else:
                raise ValueError("scrobble queue must be a list")
        except FileNotFoundError:
            return
        except (OSError, ValueError, TypeError) as exc:
            logger.warning("Could not load Last.fm offline queue %s: %s", self._queue_path, exc)
            self._set_status(fill(translate("Scrobbling", "Could not load queued scrobbles: %1"), exc))
        self.pendingCountChanged.emit()

    def _initial_status(self):
        if self._keyring_error:
            return fill(translate("Scrobbling", "System keyring unavailable: %1"), self._keyring_error)
        if not (self._api_key and self._api_secret):
            return translate("Scrobbling", "Add Last.fm API key and secret to connect.")
        return translate("Scrobbling", "Connected to Last.fm.") if self._session_key else translate("Scrobbling", "Not connected to Last.fm.")

    @Property(bool, notify=connectionChanged)
    def connected(self):
        return bool(self._session_key)

    @Property(bool, notify=statusChanged)
    def configured(self):
        return bool(self._api_key and self._api_secret)

    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    @Property(str, notify=authorizationUrlChanged)
    def authorizationUrl(self):
        return self._authorization_url

    @Property(int, notify=pendingCountChanged)
    def pendingCount(self):
        return len(self._pending)

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(int, notify=deliveryChanged)
    def rejectedCount(self):
        """Scrobbles Last.fm refused for good (since the app started): they were dropped from the queue."""
        return self._rejected_count

    @Property("QVariantList", notify=deliveryChanged)
    def rejected(self):
        """The latest of those, newest last: [{artist, track, reason}]."""
        return list(self._rejected)

    @Property(str, notify=deliveryChanged)
    def lastError(self):
        """What went wrong with the last request ("" once one works again)."""
        return self._last_error

    def _set_last_error(self, text):
        if text != self._last_error:
            self._last_error = text
            self.deliveryChanged.emit()

    def _reject(self, item, reason):
        self._rejected.append({"artist": item.get("artist", ""), "track": item.get("track", ""), "reason": reason})
        del self._rejected[:-REJECTED_KEPT]
        self._rejected_count += 1
        logger.info("Last.fm refused a scrobble (%s): dropped", reason)
        self.deliveryChanged.emit()

    @Property(bool, notify=keyRefusedChanged)
    def keyRefused(self):
        """Whether Last.fm turned down scrobbling with this key: the key itself (invalid or withdrawn), or, should
        it come to that, scrobbling needing Last.fm Pro. Scrobbles wait: nothing is sent until Try again or a new
        key. (Since 1 December 2026 an existing key still scrobbles without Pro; see core.lastfm.)"""
        return bool(self._refused)

    @Property(str, notify=keyRefusedChanged)
    def refusedWhy(self):
        """"key" (the key itself is turned down), "pro" (scrobbling needs Last.fm Pro) or ""."""
        return self._refused

    @Property(bool, notify=syncChanged)
    def lovesNeedPro(self):
        """Last.fm said loves need Last.fm Pro (since 1 December 2026): likes stay here, none sent."""
        return self._loves_need_pro

    def _refuse(self, why, error):
        logger.warning("Last.fm turned down %s: %s", "the API key" if why == "key" else "scrobbling without Pro", error)
        self._refused = why
        self._qsettings.setValue("lastfm/refused", why)
        if why == "key":
            lastfm_api.set_key_refused(True)
        self._retry_at = math.inf  # (asking again won't change its mind)
        self._pending_nowplaying = None
        self._set_status(
            translate("Scrobbling", "Last.fm turned down the API key, so scrobbles wait here until you try again or add "
                      "another key (a new key needs Last.fm Pro).") if why == "key"
            else translate("Scrobbling", "Last.fm now asks for Last.fm Pro to scrobble with this key, so scrobbles wait "
                           "here until you try again."))
        self.keyRefusedChanged.emit()

    def _accepted(self):
        if self._refused or self._qsettings.value("lastfm/refused", ""):
            self._refused = ""
            self._qsettings.setValue("lastfm/refused", "")
            lastfm_api.set_key_refused(False)
            self.keyRefusedChanged.emit()

    @Slot(str)
    def _on_loves_refused(self, why):
        if why == "key":
            lastfm_api.set_key_refused(True)
            return
        if not self._loves_need_pro:
            self._loves_need_pro = True
            self.syncChanged.emit()
        self._set_status(translate("Scrobbling", "Last.fm needs Last.fm Pro for loves now: your likes stay here and "
                                   "aren't sent. Scrobbling goes on."))

    @Slot()
    def retryNow(self):
        """Send what's waiting now instead of after the back-off (and try a key Last.fm turned down again, its
        lookups and loves too: Pro may have been taken out since)."""
        self._retry_at, self._retry_delay = 0.0, 5.0
        if self._refused or self._loves_need_pro or lastfm_api.lookups_need_pro():
            lastfm_api.set_lookups_need_pro(False)
            if self._loves_need_pro:
                self._loves_need_pro = False
                self.syncChanged.emit()
        if self._pending_nowplaying:
            self._send_nowplaying()
        self._send_pending()

    def _set_status(self, text):
        if text != self._status:
            self._status = text
            self.statusChanged.emit()

    def _store(self, fn, then=None):
        """Keyring writes on a thread of their own (a locked keyring mustn't freeze the window); then(error)
        follows on this thread once it's done."""
        def run():
            self._stored.emit(keyringwait.call(fn), then)

        threading.Thread(target=run, name="lastfm-keyring", daemon=True).start()

    @Slot(str, object)
    def _on_stored(self, error, then):
        if then is not None:
            then(error)
        elif error:
            logger.warning("Last.fm system keyring couldn't be updated: %s", error)

    def _set_authorization_url(self, url):
        if url != self._authorization_url:
            self._authorization_url = url
            self.authorizationUrlChanged.emit()

    @Slot(str, str)
    def setApiCredentials(self, api_key, api_secret):
        api_key, api_secret = api_key.strip(), api_secret.strip()
        if not api_key or not api_secret:
            self._set_status(translate("Scrobbling", "Both the Last.fm API key and secret are required."))
            return
        if self._keyring_error:
            self._set_status(fill(translate("Scrobbling", "Cannot store API credentials securely: %1"), self._keyring_error))
            return
        def then(error):
            if error:
                self._set_status(fill(translate("Scrobbling", "Could not save API credentials to the system keyring: %1"), error))
                return
            self._api_key, self._api_secret = api_key, api_secret
            self._retry_at = 0.0
            self._accepted()  # (a new key: Last.fm is asked again, the lookups too)
            lastfm_api.set_lookups_need_pro(False)
            self._loves_need_pro = False
            self.statusChanged.emit()
            self._set_status(translate("Scrobbling", "Last.fm API credentials saved securely. ")
                             + (translate("Scrobbling", "Turn off offline mode (Settings → Online & privacy) to connect your account.")
                                if net.is_offline() else translate("Scrobbling", "Next, connect your account.")))

        self._set_status(translate("Scrobbling", "Saving the API credentials…"))
        self._store(lambda: (keyring.set_password(KEYRING_SERVICE, "api_key", api_key),
                             keyring.set_password(KEYRING_SERVICE, "api_secret", api_secret)), then)

    @Slot()
    def connectAccount(self):
        if self._busy:
            return
        if not self.configured:
            self._set_status(translate("Scrobbling", "Add Last.fm API key and secret before connecting."))
            return
        if self._keyring_error:
            self._set_status(fill(translate("Scrobbling", "System keyring is required: %1"), self._keyring_error))
            return
        if net.is_offline():
            self._set_status(translate("Scrobbling", "Offline mode is on, so Hallucinate can't reach Last.fm. Turn it off in Settings → "
                             "Online & privacy to connect."))
            return
        self._set_authorization_url("")
        self._set_status(translate("Scrobbling", "Requesting Last.fm authorization token…"))
        api_key, secret = self._api_key, self._api_secret
        self._start_job(
            "token",
            lambda: api_request("auth.getToken", {}, api_key, secret, signed=False),
        )

    @Slot()
    def openAuthorizationUrl(self):
        if self._authorization_url and not QDesktopServices.openUrl(QUrl(self._authorization_url)):
            self._set_status(translate("Scrobbling", "Could not open the Last.fm authorization page in a browser."))

    @Slot()
    def completeAuthorization(self):
        if self._busy or not self._auth_token:
            return
        token = self._auth_token
        api_key, secret = self._api_key, self._api_secret
        self._set_status(translate("Scrobbling", "Completing Last.fm authorization…"))
        self._start_job(
            "session",
            lambda: api_request("auth.getSession", {"token": token}, api_key, secret),
        )

    @Slot()
    def disconnectAccount(self):
        if self._busy:
            self._set_status(translate("Scrobbling", "Wait for the current Last.fm request to finish before disconnecting."))
            return
        self._forget_session()
        self._set_authorization_url("")
        self._set_status(translate("Scrobbling", "Disconnected from Last.fm. Pending scrobbles are kept."))

    def _forget_session(self):
        """Sign out here at once, and take the session out of the keyring in the background."""
        self._session_key = ""
        self._auth_token = ""
        self._sent_nowplaying_key = ""
        self._attempted_nowplaying_key = ""
        self.connectionChanged.emit()

        def forget():
            if keyring.get_password(KEYRING_SERVICE, "session"):
                keyring.delete_password(KEYRING_SERVICE, "session")

        def then(error):
            if error:
                self._set_status(fill(translate("Scrobbling", "%1 (the session couldn't be removed from the system keyring: %2)"), self._status, error))

        self._store(forget, then)

    def _start_job(self, action, work, item=None):
        if self._busy:
            return False
        self._busy = True
        self.busyChanged.emit()

        def run():
            try:
                result = work()
                self._jobFinished.emit(action, (result, item, 0), "")
            except Exception as exc:
                self._jobFinished.emit(action, (None, item, getattr(exc, "code", 0)), str(exc) or type(exc).__name__)

        threading.Thread(target=run, name=f"lastfm-{action}", daemon=True).start()
        return True

    def _on_job_finished(self, action, payload, error):
        self._busy = False
        self.busyChanged.emit()
        result, item, code = payload
        if error:
            self._set_last_error(error)
            why = lastfm_api.refusal(code, error) if code else ""
            if why and action in ("scrobble", "nowplaying", "token", "session"):
                self._refuse(why, error)
                return
            if code in SESSION_ERRORS and action in ("nowplaying", "scrobble"):
                # the session was revoked (or the app's access taken back): asking again won't help
                self._forget_session()
                self._set_status(translate("Scrobbling", "Last.fm no longer accepts this sign-in: connect Last.fm again. "
                                 "Pending scrobbles are kept."))
                return
            if code in REJECTED_ERRORS and action == "scrobble":
                if len(item) > 1:
                    self._single = True  # one of them is at fault: find it by sending them one at a time
                elif self._pending and self._pending[0] == item[0]:
                    self._pending.pop(0)
                    self._save_queue()
                    self.pendingCountChanged.emit()
                    self._reject(item[0], error)
                    self._single = False
                self._set_status(error)
                self._send_pending()
                return
            if code in REJECTED_ERRORS and action == "nowplaying":
                self._pending_nowplaying = None  # this one won't ever be accepted; the next track's may
                self._set_status(error)
                return
            self._set_status(error)
            self._retry_delay = min(self._retry_delay * 2, MAX_RETRY_SECONDS)
            self._retry_at = time.monotonic() + self._retry_delay
            if action == "nowplaying":
                self._attempted_nowplaying_key = ""
            return
        self._retry_delay = 5.0
        self._retry_at = 0.0
        self._set_last_error("")
        self._accepted()  # (a Pro key, or Last.fm took it again)
        if action == "token":
            token = result.get("token")
            if not token:
                self._set_status(translate("Scrobbling", "Last.fm did not return an authorization token."))
                return
            self._auth_token = token
            self._set_authorization_url(f"{AUTH_URL}?{urlencode({'api_key': self._api_key, 'token': token})}")
            self._set_status(translate("Scrobbling", "Authorize Hallucinate on Last.fm, then confirm here."))
        elif action == "session":
            try:
                session_key = result["session"]["key"]
                username = result["session"].get("name", "")
            except (KeyError, TypeError, AttributeError):
                self._set_status(translate("Scrobbling", "Last.fm didn't return a session."))
                return
            def then(error):
                if error:
                    self._set_status(fill(translate("Scrobbling", "Could not store Last.fm session securely: %1"), error))
                    return
                self._session_key = session_key
                self._auth_token = ""
                self._set_authorization_url("")
                self.connectionChanged.emit()
                self._set_status(fill(translate("Scrobbling", "Connected to Last.fm as %1."), username) if username
                             else translate("Scrobbling", "Connected to Last.fm."))
                self._ensure_nowplaying()
                self._send_pending()

            self._set_status(translate("Scrobbling", "Saving the Last.fm session…"))
            self._store(lambda: keyring.set_password(KEYRING_SERVICE, "session", session_key), then)
        elif action == "nowplaying":
            self._sent_nowplaying_key = item
            self._attempted_nowplaying_key = item
            self._pending_nowplaying = None
            self._set_status(translate("Scrobbling", "Last.fm now-playing updated."))
        elif action == "scrobble":
            batch, codes = item, result
            if codes is None:  # refused, without saying which: send them one at a time to find out
                self._single = True
                self._send_pending()
                return
            if self._pending[:len(batch)] == batch:
                later = [b for b, c in zip(batch, codes) if c == DAILY_LIMIT]  # sent again later
                for b, c in zip(batch, codes):
                    if c not in (0, DAILY_LIMIT):
                        self._reject(b, translate("Scrobbling", IGNORED[c]) if c in IGNORED else translate("Scrobbling", "Last.fm didn't accept it"))
                self._pending[:len(batch)] = later
                self._save_queue()
                self.pendingCountChanged.emit()
                if later:
                    self._retry_at = time.monotonic() + 3600
                    self._set_status(fill(translate("Scrobbling", "%1: the rest are sent later."), translate("Scrobbling", IGNORED[DAILY_LIMIT])))
                    return
            if not self._pending:
                self._single = False
            if len(batch) == 1:
                self._set_status(f"Scrobbled {batch[0].get('artist', '')} — {batch[0].get('track', '')}.")
            else:
                self._set_status(f"Scrobbled {sum(1 for c in codes if c == 0)} tracks.")
            self._send_pending()

    @Slot()
    def _on_track_changed(self):
        track = dict(self.player.current or {})
        key = self._track_key(track)
        if key != self._current_key:
            self._current_key = key
            self._current_track = track
            self._new_listen()
        else:
            self._maybe_replay(self.player.position)  # the same song loaded again (repeat one)
        self._ensure_nowplaying()

    def _new_listen(self):
        """Start counting a listen afresh: a new song, or the same one heard again."""
        self._listened_ms = 0
        self._scrobbled_key = ""
        self._started_at = int(time.time())
        self._has_started_playback = bool(self.player.playing)
        self._sent_nowplaying_key = ""
        self._attempted_nowplaying_key = ""
        self._pending_nowplaying = None
        self._last_tick = time.monotonic()
        self._last_position = self.player.position

    def _maybe_replay(self, position):
        """Back at the start of a song that was already scrobbled (repeat one, or played again from the top):
        that's another listen, scrobbled again once enough of it is heard."""
        if self._scrobbled_key and self._scrobbled_key == self._current_key and position < REPLAY_START_MS:
            self._new_listen()

    @Slot()
    def _on_state_changed(self):
        self._last_tick = time.monotonic()
        self._last_position = self.player.position
        if self.player.playing and not self._has_started_playback:
            self._started_at = int(time.time())
            self._has_started_playback = True
        self._ensure_nowplaying()

    @Slot(int)
    def _on_seeked(self, position):
        self._maybe_replay(position)
        self._last_tick = time.monotonic()
        self._last_position = position

    def _track_key(self, track):
        return "\x1f".join(str(track.get(k, "")) for k in ("path", "title", "artist", "album"))

    def _ensure_nowplaying(self):
        if (not self._now_playing or not self.connected or not self.player.playing or not self._current_track
                or not counts_for_scrobbling(self._current_track)):
            return
        key = self._track_key(self._current_track)
        if key == self._sent_nowplaying_key or key == self._attempted_nowplaying_key:
            return
        self._pending_nowplaying = dict(self._current_track)
        self._send_nowplaying()

    def _send_nowplaying(self):
        track = self._pending_nowplaying
        if not self.connected or not track or self._busy or net.is_offline() or time.monotonic() < self._retry_at:
            return
        key = self._track_key(track)
        self._attempted_nowplaying_key = key
        try:
            fields = self._api_track_fields(track)
        except (TypeError, ValueError) as exc:
            self._set_status(str(exc))
            return
        self._start_job(
            "nowplaying",
            lambda: api_request("track.updateNowPlaying", fields, self._api_key, self._api_secret, self._session_key),
            item=key,
        )

    def _tick(self):
        now = time.monotonic()
        track = dict(self.player.current or {})
        key = self._track_key(track)
        if key != self._current_key:
            self._on_track_changed()
        if self.connected and self.player.playing and self._current_track:
            position = self.player.position
            if position < REPLAY_START_MS <= self._last_position:
                self._maybe_replay(position)  # it went back to the start by itself (a gapless repeat)
            self._listened_ms += heard_ms(now - self._last_tick, position - self._last_position)
            duration = int(self.player.duration or float(self._current_track.get("duration", 0)) * 1000)
            threshold = listen_threshold(self._current_track, duration, self._listen_point)
            key = self._track_key(self._current_track)
            if (key != self._scrobbled_key and threshold > 0 and self._listened_ms >= threshold
                    and counts_for_scrobbling(self._current_track)):
                self._scrobbled_key = key
                self._queue_scrobble(self._current_track, self._started_at)
        self._last_tick = now
        self._last_position = self.player.position
        if self.connected:
            if self._pending_nowplaying and time.monotonic() >= self._retry_at:
                self._send_nowplaying()
            self._send_pending()

    def _api_track_fields(self, track):
        track = scrobble_fields(track)
        artist = track.get("artist", "")
        title = track.get("title", "")
        if not artist or not title:
            raise ValueError(translate("Scrobbling", "Last.fm requires a track title and artist."))
        fields = {"artist": artist, "track": title}
        if track.get("album"):
            fields["album"] = track["album"]
        duration = int(float(track.get("duration", 0) or 0))
        if duration > 0:
            fields["duration"] = duration
        if track.get("track_no"):
            fields["trackNumber"] = int(track["track_no"])
        return fields

    def _queue_scrobble(self, track, timestamp):
        try:
            item = {
                **self._api_track_fields(track),
                "timestamp": int(timestamp),
            }
        except (TypeError, ValueError) as exc:
            self._set_status(str(exc))
            return
        self._pending.append(item)
        self._save_queue()
        self.pendingCountChanged.emit()
        if self.connected:
            self._send_pending()

    def _send_pending(self):
        if (not self.connected or self._busy or not self._pending or net.is_offline()
                or time.monotonic() < self._retry_at):
            return
        batch = [dict(item) for item in self._pending[:1 if self._single else MAX_BATCH]]

        def submit():
            result = api_request(
                "track.scrobble", scrobble_params(batch), self._api_key, self._api_secret, self._session_key
            )
            return scrobble_codes(result, len(batch))

        self._start_job(
            "scrobble",
            submit,
            item=batch,
        )

    def _save_queue(self):
        try:
            self._data_dir.mkdir(parents=True, exist_ok=True)
            temporary = self._queue_path.with_suffix(".tmp")
            temporary.write_text(json.dumps(self._pending, ensure_ascii=False), encoding="utf-8")
            os.replace(temporary, self._queue_path)
        except (OSError, TypeError, ValueError) as exc:
            logger.warning("Could not persist Last.fm offline queue to %s: %s", self._queue_path, exc)
            self._set_status(fill(translate("Scrobbling", "Could not persist offline scrobbles: %1"), exc))

    @Property(str, notify=syncChanged)
    def listenPoint(self):
        """When a song is scrobbled: one of LISTEN_POINTS."""
        return self._listen_point

    @Slot(str)
    def setListenPoint(self, point):
        self._listen_point = listen_point(point)
        self._qsettings.setValue("lastfm/scrobblePoint", self._listen_point)
        self.syncChanged.emit()

    @Property(bool, notify=syncChanged)
    def nowPlaying(self):
        """Tell Last.fm what's playing as it starts ("Scrobbling now" on the profile). Off: only scrobbles."""
        return self._now_playing

    @Slot(bool)
    def setNowPlaying(self, on):
        self._now_playing = bool(on)
        self._qsettings.setValue("lastfm/nowPlaying", self._now_playing)
        if not self._now_playing:
            self._pending_nowplaying = None
        self.syncChanged.emit()

    # --- loves ⇄ Liked Songs ---------------------------------------------------------------------------
    @Property(bool, notify=syncChanged)
    def syncLoves(self):
        """Liking a song loves it on Last.fm, and unliking unloves it."""
        return self._sync_loves

    @Slot(bool)
    def setSyncLoves(self, on):
        self._sync_loves = bool(on)
        self._qsettings.setValue("lastfm/syncLoves", self._sync_loves)
        self.syncChanged.emit()

    @Property(bool, notify=syncChanged)
    def lovesBusy(self):
        return self._loves_busy

    def love(self, tracks, loved):
        """Love (or unlove) these [(artist, title)] on Last.fm, in the background. Nothing while offline or
        without the sync switched on; a failure is reported in the status, not retried."""
        if not (self._sync_loves and self.connected) or net.is_offline() or self._loves_need_pro or self._refused:
            return
        method = "track.love" if loved else "track.unlove"
        key, secret, sk = self._api_key, self._api_secret, self._session_key

        def run():
            for artist, title in tracks[:200]:
                if artist and title:
                    try:
                        api_request(method, {"artist": artist, "track": title}, key, secret, sk)
                    except RuntimeError as exc:
                        logger.info("Last.fm %s failed: %s", method, exc)
                        why = lastfm_api.refusal(getattr(exc, "code", 0), str(exc))
                        if why:  # (Pro needed, or the key turned down: the rest would fail the same way)
                            self._loves_refused.emit(why)
                            return

        threading.Thread(target=run, name="lastfm-love", daemon=True).start()

    @Slot()
    def importLoves(self):
        """Fetch the tracks you've loved on Last.fm; lovesImported() hands them over to be liked."""
        if self._loves_busy or not self.connected:
            return
        if net.is_offline():
            self._set_status(translate("Scrobbling", "Offline mode is on, so your Last.fm loves can't be fetched."))
            return
        self._loves_busy = True
        self.syncChanged.emit()
        key, secret, sk = self._api_key, self._api_secret, self._session_key

        def run():
            try:
                self._loves_done.emit(loved_tracks(key, secret, sk))
            except LastFmError as exc:
                why = lastfm_api.refusal(exc.code, str(exc))
                self._loves_done.emit("pro" if why == "pro" else str(exc))
            except (RuntimeError, KeyError, TypeError, ValueError) as exc:
                self._loves_done.emit(str(exc))

        threading.Thread(target=run, name="lastfm-loves", daemon=True).start()

    @Slot(object)
    def _on_loves_done(self, result):
        self._loves_busy = False
        self.syncChanged.emit()
        if result == "pro":
            self._loves_need_pro = True
            self.syncChanged.emit()
            self._set_status(translate("Scrobbling", "Fetching your Last.fm loves needs Last.fm Pro now (since 1 December "
                                       "2026). Scrobbling goes on without it."))
            return
        if isinstance(result, str):
            self._set_status(fill(translate("Scrobbling", "Couldn't fetch your Last.fm loves: %1"), result))
            return
        self.lovesImported.emit(result)

    @Slot()
    def shutdown(self):
        self._timer.stop()
