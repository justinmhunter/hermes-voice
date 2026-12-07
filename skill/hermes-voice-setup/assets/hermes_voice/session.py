"""Map Home Assistant conversations/devices to Hermes session ids."""

from __future__ import annotations

import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    MAX_HEADER_LEN,
    SESSION_PER_DEVICE,
    STORAGE_KEY_PREFIX,
    STORAGE_VERSION,
)

_UNSAFE = re.compile(r"[^A-Za-z0-9_.:-]")
_FRESH_SUFFIX = re.compile(r"-r\d+$")
_SAVE_DELAY = 10
_MAX_RENAMED = 50


def _safe(part: str) -> str:
    """Hermes uses session ids in file names: keep them to a conservative charset."""
    return _UNSAFE.sub("_", part)


def conversation_session_id(conversation_id: str) -> str:
    """Session id for per_conversation mode."""
    return f"ha-{_safe(conversation_id)}"[:MAX_HEADER_LEN]


class SessionResolver:
    """Resolve the Hermes session id for a turn.

    per_conversation: "ha-<conversation_id>". HA itself starts a new conversation id after
    5 minutes of silence, so this follows HA's own idea of a conversation.

    per_device: "ha-dev-<device>-<window>". A window starts at the first turn and stays open while
    turns keep arriving less than ``idle_reset_minutes`` apart. Window state survives restarts
    (HA storage helper). Turns without a device (typed text, REST calls) use the HA user id,
    then the conversation id, as the "device".

    Either way, a session that went bad (stuck.py) is swapped for a fresh one (``async_fresh``), and the
    turns after it go to the fresh one too.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
    ) -> None:
        """Initialize the resolver."""
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}.{entry_id}")
        self._windows: dict[str, dict[str, float]] = {}
        self._renamed: dict[str, str] = {}  # a bad session -> the fresh one that replaced it
        self._stamp = 0  # the last fresh session's, so two in the same millisecond differ
        self._loaded = False

    async def async_load(self) -> None:
        """Load window state."""
        data = await self._store.async_load()
        self._windows = dict((data or {}).get("windows", {}))
        self._renamed = dict((data or {}).get("renamed", {}))
        self._loaded = True

    def _save(self) -> None:
        self._store.async_delay_save(
            lambda: {"windows": self._windows, "renamed": self._renamed}, _SAVE_DELAY
        )

    def _current(self, session_id: str) -> str:
        seen = set()
        while session_id in self._renamed and session_id not in seen:
            seen.add(session_id)
            session_id = self._renamed[session_id]
        return session_id

    async def async_fresh(self, session_id: str) -> str:
        """Replace a session that went bad with a new one, for this turn and the ones after it."""
        if not self._loaded:
            await self.async_load()
        base = _FRESH_SUFFIX.sub("", session_id)
        stamp = self._stamp = max(int(dt_util.utcnow().timestamp() * 1000), self._stamp + 1)
        fresh = f"{base[: MAX_HEADER_LEN - 16]}-r{stamp}"
        self._renamed[session_id] = fresh
        while len(self._renamed) > _MAX_RENAMED:
            del self._renamed[next(iter(self._renamed))]
        self._save()
        return fresh

    @property
    def windows(self) -> dict[str, dict[str, float]]:
        """Current window state (for diagnostics)."""
        return self._windows

    @staticmethod
    def device_key(device_id: str | None, user_id: str | None, conversation_id: str) -> str:
        """Pick the stable key a per_device window hangs off."""
        if device_id:
            return _safe(device_id)
        if user_id:
            return f"user-{_safe(user_id)}"
        return f"conv-{_safe(conversation_id)}"

    async def async_resolve(
        self,
        *,
        mode: str,
        conversation_id: str,
        device_id: str | None,
        user_id: str | None,
        idle_reset_minutes: float,
    ) -> str:
        """Return the session id for this turn and record the activity."""
        if not self._loaded:
            await self.async_load()
        if mode != SESSION_PER_DEVICE:
            return self._current(conversation_session_id(conversation_id))
        key = self.device_key(device_id, user_id, conversation_id)
        now = dt_util.utcnow().timestamp()
        window = self._windows.get(key)
        if window is None or now - window["last"] > idle_reset_minutes * 60:
            window = {"start": now, "last": now}
        else:
            window = {"start": window["start"], "last": now}
        self._windows[key] = window
        self._save()
        return self._current(f"ha-dev-{key}-{int(window['start'])}"[:MAX_HEADER_LEN])
