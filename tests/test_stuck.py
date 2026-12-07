"""A session that went bad is noticed and the turn asked again in a fresh one (stuck.py)."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.hermes_voice.const import CONF_SESSION_MODE, CONF_STREAM, SESSION_PER_DEVICE
from custom_components.hermes_voice.stuck import stuck, suspicious

from .conftest import reply
from .test_streaming import CHAT, SSE, _assistant_text, _say, _setup, chunk, stream, tool

PREVIOUS = ("Give me the NFL scores for this week.", "Fetching the NFL scores for this week, Amigo.")


@pytest.mark.parametrize(
    ("heard", "said", "previous", "why"),
    [
        # The replies from the session that went bad (12-06).
        ("What are today's NFL scores?", "fetching today's NFL scores.", PREVIOUS, "stall"),
        ("Tell me today's NFL scores.", "Fetching today's NFL scores, Amigo.", None, "stall"),
        (
            "Hey Do.",
            "Fetching today's NFL scores, Amigo.",
            ("x", "Fetching today's NFL scores, Amigo."),
            "stall",
        ),
        ("What are the NFL scores?", "Let me check.", None, "stall"),
        ("What are the NFL scores?", "One moment.", None, "stall"),
        (
            "What are the NFL scores for today?",
            "I can't check that from here. Let's fetch the NFL scores for today instead.",
            PREVIOUS,
            "refusal",
        ),
        ("What is Spanish for sloth?", "I can't check that from here.", PREVIOUS, "refusal"),
        (
            "What is Spanish for sloth?",
            "I can't check that from here.",
            None,
            None,
        ),  # a fresh session's stands
        (
            "Hey Do.",
            "What can I do for Olaf Mido, Amigo?",
            ("Olaf Mido.", "What can I do for Olaf Mido, Amigo?"),
            "echo",
        ),
        # Fine.
        ("Thanks.", "You're welcome.", PREVIOUS, None),
        ("What's the weather?", "It's fifty-five and clear.", PREVIOUS, None),
        ("Say that again.", "The Bears won.", ("Who won?", "The Bears won."), None),
        ("Turn it up.", "Okay.", ("Turn it down.", "Okay."), None),  # too short to be an echo
        (
            "Tell me about the game.",
            "Checking the box score, the Bears won twenty-seven to nine with three touchdowns from their quarterback "
            "and a late interception that sealed it.",
            PREVIOUS,
            None,
        ),
    ],
)
def test_stuck(heard: str, said: str, previous: tuple[str, str] | None, why: str | None) -> None:
    assert stuck(heard, said, previous) == why


def test_suspicious_start() -> None:
    assert suspicious("Fetching today's scores.", None)
    assert suspicious("Fetching today's NFL", PREVIOUS)
    assert not suspicious("The Bears won.", PREVIOUS)
    assert not suspicious("The Bears won.", None)


def _replies(aioclient_mock: AiohttpClientMocker, *bodies: str | dict[str, Any]) -> None:
    """Answer successive chat requests with these bodies, in order (the last one repeats)."""
    queue = list(bodies)

    async def answer(method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        body = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(body, dict):
            return AiohttpClientMockResponse(method, url, json=body)
        return AiohttpClientMockResponse(method, url, text=body, headers=SSE)

    aioclient_mock.post(CHAT, side_effect=answer)


def _sessions(aioclient_mock: AiohttpClientMocker) -> list[str]:
    return [
        c[3]["X-Hermes-Session-Id"]
        for c in aioclient_mock.mock_calls
        if str(c[1]).endswith("/chat/completions")
    ]


async def test_stall_is_asked_again_in_a_fresh_session(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, caplog: pytest.LogCaptureFixture
) -> None:
    """The promise is never said; the fresh session's answer is, and later turns stay in that session."""
    await _setup(hass, aioclient_mock, {CONF_SESSION_MODE: SESSION_PER_DEVICE})
    _replies(
        aioclient_mock,
        stream(chunk("Fetching today's "), chunk("NFL scores, Amigo."), chunk(finish="stop")),
        stream(
            tool("c1", "running", "mcp__smartframe__get_scores"),
            tool("c1", "completed"),
            chunk("The Bears won."),
        ),
        stream(chunk("You're welcome."), chunk(finish="stop")),
    )
    result = await _say(hass, "What are today's NFL scores?")
    assert _assistant_text(hass, result) == "One moment. The Bears won."
    assert "Fetching" not in _assistant_text(hass, result)
    await _say(hass, "Thanks.")
    first, retry, later = _sessions(aioclient_mock)
    assert retry != first and retry.startswith(first + "-r")
    assert later == retry
    assert "looked stuck (stall)" in caplog.text


async def test_promise_then_tool_is_fine(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """ "Let me check." followed by a tool call is how it should go: said, and not asked again."""
    await _setup(hass, aioclient_mock)
    _replies(
        aioclient_mock,
        stream(chunk("Let me check. "), tool("c1", "running"), tool("c1", "completed"), chunk("Done.")),
    )
    result = await _say(hass)
    assert _assistant_text(hass, result) == "Let me check. Done."
    assert len(_sessions(aioclient_mock)) == 1


async def test_refusal_in_a_new_session_stands(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Nothing to go bad yet: "I can't check that from here." is the answer."""
    await _setup(hass, aioclient_mock, {CONF_SESSION_MODE: SESSION_PER_DEVICE})
    _replies(aioclient_mock, stream(chunk("I can't check that from here."), chunk(finish="stop")))
    result = await _say(hass, "What's the price of gold?")
    assert _assistant_text(hass, result) == "I can't check that from here."
    assert len(_sessions(aioclient_mock)) == 1


async def test_refusal_and_echo_after_history(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """In a session with history, a refusal and a repeat of the last reply are asked again, once each."""
    await _setup(hass, aioclient_mock, {CONF_SESSION_MODE: SESSION_PER_DEVICE})
    _replies(
        aioclient_mock,
        stream(chunk("What can I do for Olaf Mido, Amigo?"), chunk(finish="stop")),  # "Olaf Mido."
        stream(chunk("What can I do for Olaf Mido, Amigo?"), chunk(finish="stop")),  # "Hey Do." -> echo
        stream(chunk("Hi there."), chunk(finish="stop")),  # fresh session
        stream(chunk("I can't check that from here."), chunk(finish="stop")),  # "What's Spanish for sloth?"
        stream(chunk("Perezoso."), chunk(finish="stop")),  # fresh session
    )
    await _say(hass, "Olaf Mido.")
    assert _assistant_text(hass, await _say(hass, "Hey Do.")).endswith("Hi there.")
    assert _assistant_text(hass, await _say(hass, "What's Spanish for sloth?")).endswith("Perezoso.")
    s = _sessions(aioclient_mock)
    assert len(s) == 5
    assert s[0] == s[1] != s[2] == s[3] != s[4]


async def test_retry_only_once(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """A fresh session that stalls too is said as it is: no loop."""
    await _setup(hass, aioclient_mock)
    _replies(aioclient_mock, stream(chunk("Fetching the scores."), chunk(finish="stop")))
    assert _assistant_text(hass, await _say(hass)) == "Fetching the scores."
    assert len(_sessions(aioclient_mock)) == 2


async def test_not_streaming_too(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """With streaming off, the stuck reply is asked again the same way."""
    await _setup(hass, aioclient_mock, {CONF_STREAM: False})
    _replies(aioclient_mock, reply("Fetching the scores."), reply("The Bears won."))
    assert _assistant_text(hass, await _say(hass)) == "The Bears won."
    s = _sessions(aioclient_mock)
    assert len(s) == 2 and s[0] != s[1]
