"""Tell when a Hermes session has gone bad, so the turn can be asked again in a fresh one.

A small model copies its own earlier replies. A few misheard fragments in one session ("Olaf Mido.",
"KO that SAMEGO.") and it answered "What can I do for Olaf Mido, Amigo?"; from there "What are today's NFL
scores?" got "Fetching today's NFL scores." with no tool call, four times over, and "Hey Do." got the
same. Signs of that, in a reply that ran no tool:

- a stall: it only says it's about to look something up ("Fetching…", "Let me check.", "One moment.");
- a refusal ("I can't check that from here.") in a session with history: a fresh session gives the real
  answer, or the same refusal, which then stands;
- an echo: the same reply as the turn before, to something else (not "say that again").
"""

from __future__ import annotations

from difflib import SequenceMatcher
import re

# Only a reply that's just the promise: "Fetching the NFL scores for this week, Amigo."
STALL = re.compile(
    r"^\W*(?:(?:ok(?:ay)?|sure|alright|all right)\b[\s,.!]*)?"
    r"(?:fetching|checking|getting|grabbing|pulling up|looking (?:up|into|that up)|searching|"
    r"let me (?:check|get|grab|look|fetch|see|find|pull)|let'?s (?:check|get|fetch|see|find)|"
    r"one moment|just a (?:moment|sec(?:ond)?)|hold on|give me a (?:moment|sec(?:ond)?)|"
    r"i(?:'ll| will| am going to|'m going to) (?:check|get|grab|look|fetch|find|pull))\b",
    re.IGNORECASE,
)
STALL_MAX = 120  # characters: longer than that, the reply says more than the promise
REFUSAL = re.compile(r"\bI can(?:'|no)t check that from here\b", re.IGNORECASE)
ECHO_RATIO = 0.85
ECHO_MIN_WORDS = 4  # "Okay." or "Acknowledged." twice is fine
# Asked to say it again: the same reply is right.
REPEAT = re.compile(r"\b(?:again|repeat|come again|pardon|what did you say|what was that)\b", re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?](?:\s|$)")
_WORDS = re.compile(r"[a-z0-9']+")
# Names it calls the user, copied from turn to turn ("…, Amigo.").
_FILLER = {"amigo", "friend", "buddy", "pal", "sir", "captain"}


def _norm(text: str) -> str:
    return " ".join(w for w in _WORDS.findall(text.lower()) if w not in _FILLER)


def _similar(a: str, b: str) -> bool:
    a, b = _norm(a), _norm(b)
    return bool(a and b) and SequenceMatcher(None, a, b).ratio() >= ECHO_RATIO


def _echo(reply: str, last: str) -> bool:
    return len(_norm(reply).split()) >= ECHO_MIN_WORDS and _similar(reply, last)


def decided(text: str) -> bool:
    """Whether enough of the reply has come to judge its start: a whole sentence, or a long fragment."""
    return bool(_SENTENCE_END.search(text)) or len(text) >= STALL_MAX


def suspicious(text: str, previous: tuple[str, str] | None) -> bool:
    """The reply's start could be a stall, a refusal or an echo: hold it back until the turn ends."""
    if STALL.search(text) or REFUSAL.search(text):
        return True
    return previous is not None and _echo(text, previous[1][: len(text) + 20])


def stuck(heard: str, reply: str, previous: tuple[str, str] | None) -> str | None:
    """Why a whole reply that ran no tool looks like a bad session, or None.

    ``previous`` is this session's last turn as (what was heard, what was said), None in a new session.
    """
    if STALL.search(reply) and len(reply.strip()) <= STALL_MAX:
        return "stall"
    if previous is None:
        return None  # a fresh session's refusal or answer stands
    if REFUSAL.search(reply):
        return "refusal"
    if _echo(reply, previous[1]) and not _similar(heard, previous[0]) and not REPEAT.search(heard):
        return "echo"
    return None
