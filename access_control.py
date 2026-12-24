"""Single-process administrator access and shared archive refresh controls."""
from collections import deque
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import logging
import math
import os
from threading import Lock
from time import monotonic

from live import refresh

PASSWORD_ENV = "LOTTO_ADMIN_PASSWORD"
SESSION_SECONDS = 30 * 60
LOGIN_WINDOW_SECONDS = 60
MAX_FAILED_LOGINS = 5
AUTO_REFRESH_SECONDS = 300
MANUAL_REFRESH_SECONDS = 60
MIN_PASSWORD_LENGTH = 20
MAX_PASSWORD_LENGTH = 256

logger = logging.getLogger("lotto.security")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False


@dataclass(frozen=True)
class AdminSession:
    """Server-side authorization state, never a browser access token."""
    expires_at: float
    credential_digest: bytes


class AdminGuard:
    def __init__(self, password_reader=None, clock=monotonic):
        self._password_reader = password_reader or (lambda: os.environ.get(PASSWORD_ENV, ""))
        self._clock = clock
        self._lock = Lock()
        self._failures = deque()

    def _configured_digest(self):
        password = self._password_reader()
        if not isinstance(password, str) or not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
            return None
        if not password.strip():
            return None
        return sha256(password.encode("utf-8")).digest()

    def enabled(self):
        return self._configured_digest() is not None

    def valid(self, session):
        # The state is generated only by login and kept in server-side session state.
        digest = self._configured_digest()
        return (
            digest is not None
            and isinstance(session, AdminSession)
            and self._clock() < session.expires_at
            and compare_digest(session.credential_digest, digest)
        )

    def login(self, submitted):
        """Return (status, session). Failures are shared by all browser sessions."""
        with self._lock:
            digest = self._configured_digest()
            if digest is None:
                return "disabled", None
            now = self._clock()
            while self._failures and now - self._failures[0] >= LOGIN_WINDOW_SECONDS:
                self._failures.popleft()
            if len(self._failures) >= MAX_FAILED_LOGINS:
                return "limited", None
            correct = (
                isinstance(submitted, str)
                and len(submitted) <= MAX_PASSWORD_LENGTH
                and compare_digest(sha256(submitted.encode("utf-8")).digest(), digest)
            )
            if not correct:
                self._failures.append(now)
                logger.warning("admin_login_rejected")
                return "invalid", None
            self._failures.clear()
            logger.info("admin_login_succeeded")
            return "ok", AdminSession(now + SESSION_SECONDS, digest)

    def logout(self, session):
        if self.valid(session):
            logger.info("admin_logout")


class RefreshCooldown(Exception):
    def __init__(self, seconds):
        self.seconds = seconds
        super().__init__(f"Try again in {seconds} seconds.")


class ArchiveService:
    """One shared refresh cache per server process; no browser can clear it."""
    def __init__(self, loader, auth, clock=monotonic):
        self._loader = loader
        self._auth = auth
        self._clock = clock
        self._lock = Lock()
        self._last_attempt = None
        self._result = None

    def _reload_locked(self):
        try:
            self._result = self._loader()
            return self._result
        finally:
            self._last_attempt = self._clock()

    def get(self):
        """Public access: one automatic archive check every five minutes on use."""
        with self._lock:
            if (self._last_attempt is None
                    or self._clock() - self._last_attempt >= AUTO_REFRESH_SECONDS):
                return self._reload_locked()
            return self._result

    def force(self, session):
        """Privileged operation, with an independent server-side access check."""
        with self._lock:
            if not self._auth.valid(session):
                raise PermissionError("Administrator sign-in required.")
            if self._last_attempt is not None:
                remaining = MANUAL_REFRESH_SECONDS - (self._clock() - self._last_attempt)
                if remaining > 0:
                    raise RefreshCooldown(math.ceil(remaining))
            # Authentication is evaluated after acquiring the lock, not just in the UI.
            logger.info("admin_archive_refresh_started")
            result = self._reload_locked()
            logger.info("admin_archive_refresh_completed source_available=%s", bool(result[2]))
            return result


# This imported module persists across Streamlit script reruns and browser sessions.
# Its state is not part of Streamlit's user-clearable data/resource caches.
admin_guard = AdminGuard()
archive_service = ArchiveService(refresh, admin_guard)
