"""Turn agent text into something a TTS engine can read aloud."""

from __future__ import annotations

import re

_CODE_FENCE = re.compile(r"```.*?(```|$)", re.DOTALL)
_INLINE_CODE = re.compile(r"`([^`]*)`")
_MD_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]+)\]\((?:[^()]|\([^)]*\))*\)")
_URL = re.compile(r"(?:https?://|www\.)[^\s<>()\[\]]+[^\s<>()\[\].,;:!?'\"]", re.IGNORECASE)
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*")
_QUOTE = re.compile(r"^\s{0,3}>\s?")
_BULLET = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+")
_HR = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_EMPHASIS = re.compile(r"(\*\*|__|\*|_|~~)(?=\S)(.+?)(?<=\S)\1")
_HTML_TAG = re.compile(r"</?[A-Za-z][^>]*>")
# Markup the model makes up or copies from its prompt, never meant to be heard: "[OUT-OF-BAND USER
# MESSAGE — a direct message from the user, …] Amigo [/OUT-OF-BAND USER MESSAGE]" (12-06), "[TOOL RESULT]",
# or the local time note hermes_voice puts on the user's message ("[Current local date and time: …]").
_MARKUP = re.compile(
    r"\[/?[A-Z][A-Z0-9_-]+(?:\s+[A-Z][A-Z0-9_-]+)*(?:\s*[\u2014\u2013:-][^\]\n]*)?\]"
    r"|\[Current local date and time:[^\]\n]*\]"
)
_EMOJI = re.compile(
    "["
    "\U0001f000-\U0001faff"  # pictographs, emoticons, transport, symbols & pictographs ext.
    "\U00002600-\U000027bf"  # misc symbols, dingbats
    "\U0001f1e6-\U0001f1ff"  # flags
    "\U00002b00-\U00002bff"  # arrows / stars
    "\U0000fe0f\U0000200d\U000020e3"  # variation selector, ZWJ, keycap
    "]+"
)
_SPACES = re.compile("[ \t\u00a0]+")


def _table_row(line: str) -> str | None:
    stripped = line.strip()
    if stripped.count("|") >= 2:
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        cells = [c for c in cells if c]
        return ", ".join(cells) if cells else None
    return None


# Written one way, said another: what a TTS engine reads wrong. "7:00 PM" is "7 PM" and "7:08" "7 oh 8" (not
# "zero zero", "zero eight"), a game clock's "8:00 left" is "8 minutes left" (not "8 o'clock left"), "54°F" is "54 degrees" (not "degrees eff"),
# "mph", "min" and "h" are spelled out, "vs" isn't "vee ess", "w/" isn't "double-u slash", a time range's dash
# is "to" (it's dropped), so is a score's hyphen ("107-114"), a team's record "(10-1)" is "10 and 1" (not "10 dash 1"), "High St" isn't "High
# Saint", "1/2" is "half" and a slash between words is a pause.
_SAY_RULES = (
    (re.compile(r"(\d(?:\s?[AaPp]\.?[Mm]\b\.?)?)\s*[\u2013\u2014]\s*(?=\d)"), r"\1 to "),
    (re.compile(r"(\d)\s*°\s*C\b"), r"\1 degrees Celsius"),
    (re.compile(r"(\d)\s*(?:°\s*F|degrees? F(?:ahrenheit)?)\b"), r"\1 degrees"),
    (re.compile(r"(\d)\s*°"), r"\1 degrees"),
    (re.compile(r"(\d)\s*mph\b", re.IGNORECASE), r"\1 miles per hour"),
    (re.compile(r"\b(\d{1,2}):00\s?(?=[AaPp]\.?[Mm]\b)"), r"\1 "),
    (re.compile(r"\b1:00(?=\s*(?:left|remaining)\b)"), "1 minute"),
    (re.compile(r"\b(\d{1,2}):00(?=\s*(?:left|remaining)\b)"), r"\1 minutes"),
    (re.compile(r"\b(\d{1,2}):00\b"), r"\1 o'clock"),
    (re.compile(r"\b(\d{1,2}):0([1-9])\b"), r"\1 oh \2"),
    (re.compile(r"(\d)\s*mins?\b(?=\s+(?:walk|drive|ride|trip|wait)\b)"), r"\1 minute"),
    (re.compile(r"\b1\s*mins?\b"), "1 minute"),
    (re.compile(r"(\d)\s*mins?\b"), r"\1 minutes"),
    (re.compile(r"\b1\s*(?:h|hrs?)\b"), "1 hour"),
    (re.compile(r"(\d)\s*(?:h|hrs?)\b"), r"\1 hours"),
    (re.compile(r"\bvs\b\.?", re.IGNORECASE), "versus"),
    (re.compile(r"\bw/o\b\s*", re.IGNORECASE), "without "),
    (re.compile(r"\bw/\s*", re.IGNORECASE), "with "),
    (re.compile(r"\((\d{1,3})-(\d{1,3})-(\d{1,3})\)"), r"(\1, \2 and \3)"),
    (re.compile(r"\((\d{1,3})-(\d{1,3})\)"), r"(\1 and \2)"),
    # A score or range with a plain hyphen ("trailing 107-114", "open 9-5") is "to", not "dash". Not a date
    # (2026-12-01), a phone number or a 3-part record: no digit, hyphen or slash on either side.
    (re.compile(r"(?<![\d\-/.,:])(\d{1,2})-(\d{1,2})-(\d{1,2})(?![\-\d/])"), r"\1, \2 and \3"),
    (re.compile(r"(?<![\d\-/.,:])(\d{1,3})-(\d{1,3})(?![\-\d/])"), r"\1 to \2"),
    (re.compile(r"\b([A-Z][a-z]+) St\b(?!\.? [A-Z][a-z])"), r"\1 Street"),
    (re.compile(r"\b([A-Z][a-z]+) Ave\b"), r"\1 Avenue"),
    (re.compile(r"\b([A-Z][a-z]+) Blvd\b"), r"\1 Boulevard"),
    (re.compile(r"\b([A-Z][a-z]+) Rd\b"), r"\1 Road"),
    (re.compile(r"(?<![\d/])(?:1/2|\u00bd)(?![\d/])"), "half"),
    (re.compile(r"(?<=[A-Za-z])\s*/\s*(?=[A-Za-z])"), ", "),
)
# Offers and sign-offs a small model tacks on ("Is there anything else you'd like to add?", "Would you like to
# hear more?", "Let me know if you need anything", "Have a great evening!"): on a speaker they're worse than
# useless, because a reply that ends in a question reopens the microphone and the conversation loops ("No." ->
# another offer). Dropped from what's spoken; a real question ("Which room?") is kept.
_OFFER = re.compile(
    r"(?:^|(?<=[.!?]\s))\s*(?:(?:okay|ok|alright|all right|sure|great)[,!.]?\s+)?"
    r"(?:is there (?:anything|something) else|anything else|would you like|do you (?:want|need) (?:me|anything|to|any|more)|"
    r"can i (?:help|do)|(?:how )?(?:else )?can i help|let me know if|feel free to|if you need anything|"
    r"if there's anything else|have a (?:great|good|nice|wonderful|lovely))\b[^.!?]*[.!?]?",
    re.IGNORECASE,
)


def drop_offers(text: str) -> str:
    """Remove offers and sign-offs (_OFFER) from spoken text."""
    return _SPACES.sub(" ", _OFFER.sub("", text)).strip()


# A state after a place ("Phoenix, AZ") is read as a word ("az", "kah"): say the state. OK is left alone
# ("Sure, OK").
_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "D.C.", "FL": "Florida",
    "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri",
    "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}  # fmt: skip
_PLACE_STATE = re.compile(r"\b([A-Z][a-z]+), (" + "|".join(_STATES) + r")\b(?![-'\u2019])")

# A day of the month is said as an ordinal: "December 3" (or "Dec. 3", "December 3rd") is "December third",
# not "December three"; "on the 3rd" is "on the third". Not a time ("Dec 3:00") or a year ("May 2026").
_MONTHS = {
    "Jan": "January", "Feb": "February", "Mar": "March", "Apr": "April", "Jun": "June", "Jul": "July",
    "Aug": "August", "Sep": "September", "Sept": "September", "Oct": "October", "Nov": "November",
    "Dec": "December",
}  # fmt: skip
_ORDINALS = (
    "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh",
    "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth",
    "twentieth", "twenty-first", "twenty-second", "twenty-third", "twenty-fourth", "twenty-fifth", "twenty-sixth",
    "twenty-seventh", "twenty-eighth", "twenty-ninth", "thirtieth", "thirty-first",
)  # fmt: skip
_MONTH_DAY = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December|"
    + "|".join(_MONTHS)
    + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!\d|:\d)"  # not a time ("May 5:30"); "December 5:" is a date
)
_THE_DAY = re.compile(r"\b([Tt]he)\s+(\d{1,2})(?:st|nd|rd|th)\b")


def _month_day(m: re.Match[str]) -> str:
    day = int(m.group(2))
    if not 1 <= day <= 31:
        return m.group(0)
    return f"{_MONTHS.get(m.group(1), m.group(1))} {_ORDINALS[day - 1]}"


# A number from 100 to 999 is said in words ("114" -> "one hundred fourteen"): Piper's phonemizer runs
# "one hundred" together into one word for digits, which the voice slurs ("Bucks 114, Knicks 103").
# Not a price ($129), a decimal or a thousands group (1.129, 1,129), a time (2:37), a phone number or range
# (555-123), a percent (125%), an ordinal (101st), a longer number, or an address ("211 Beale Street",
# said "two eleven").
_ONES = ("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")  # fmt: skip
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_HUNDREDS = re.compile(r"(?<![\d$£€.,:/#\-])\b([1-9]\d\d)\b(?![.,:/]\d|%|-\d|\s+[A-Z][a-z])")


def _hundreds(m: re.Match[str]) -> str:
    n = int(m.group(1))
    words = f"{_ONES[n // 100]} hundred"
    rest = n % 100
    if rest >= 20:
        words += f" {_TENS[rest // 10]}" + (f"-{_ONES[rest % 10]}" if rest % 10 else "")
    elif rest:
        words += f" {_ONES[rest]}"
    return words


def _the_day(m: re.Match[str]) -> str:
    day = int(m.group(2))
    return f"{m.group(1)} {_ORDINALS[day - 1]}" if 1 <= day <= 31 else m.group(0)


SayAs = tuple[tuple[re.Pattern[str], str], ...]


def parse_say_as(text: str | None) -> SayAs:
    """Parse the Pronunciations option: one `written: spoken` per line (or `written = spoken`).

    Whole words, any case, except a written side in capitals ("SAN", an airport) only matches capitals, so
    "San Diego" is left alone. The spoken side is a respelling ("Toosahn") or, for Piper, phonemes in
    double brackets ("[[ IPA phonemes ]]"). Lines without a separator, and blank lines, are skipped.
    """
    pairs = []
    for line in (text or "").splitlines():
        written, sep, spoken = line.partition(":") if ":" in line else line.partition("=")
        written, spoken = written.strip(), spoken.strip()
        if sep and written and spoken:
            letters = [c for c in written if c.isalpha()]
            flags = 0 if len(letters) > 1 and all(c.isupper() for c in letters) else re.IGNORECASE
            pairs.append((re.compile(r"(?<!\w)" + re.escape(written) + r"(?!\w)", flags), spoken))
    # Longest first, so "Alameda County" wins over "Alameda".
    pairs.sort(key=lambda pair: -len(pair[0].pattern))
    return tuple(pairs)


def say_as(text: str, pronunciations: SayAs = ()) -> str:
    """Units and abbreviations, states after a place, days of the month, numbers in the hundreds, then the Pronunciations option."""
    for pattern, spoken in _SAY_RULES:
        text = pattern.sub(spoken, text)
    text = _PLACE_STATE.sub(lambda m: f"{m.group(1)}, {_STATES[m.group(2)]}", text)
    text = _MONTH_DAY.sub(_month_day, text)
    text = _THE_DAY.sub(_the_day, text)
    text = _HUNDREDS.sub(_hundreds, text)
    for pattern, spoken in pronunciations:
        text = pattern.sub(spoken.replace("\\", "\\\\"), text)  # taken literally, backslashes too
    return text


def clean_for_voice(text: str, unsay_name: bool = True, pronunciations: SayAs = ()) -> str:
    """Strip markdown, code, URLs, emoji and tables; collapse whitespace; say things as they're said.

    Code blocks are dropped (they cannot be read aloud). URLs become the word "link"
    (a markdown link keeps its label). Table rows become comma-separated sentences.
    "54°F" becomes "54 degrees" (_SAY_RULES), "Phoenix, AZ" "Phoenix, Arizona", "December 3" "December third", and `pronunciations`
    (parse_say_as) swap in how a word is said. Offers like "Anything else?" are dropped (_OFFER), and so is
    bracketed markup like "[OUT-OF-BAND USER MESSAGE …]" (_MARKUP).
    """
    if not text:
        return ""
    text = text.replace("\r\n", "\n")
    text = _CODE_FENCE.sub(" ", text)
    text = _MD_IMAGE.sub(lambda m: m.group(1), text)
    text = _MD_LINK.sub(lambda m: m.group(1), text)
    text = _URL.sub("link", text)
    text = _INLINE_CODE.sub(lambda m: m.group(1), text)
    text = _HTML_TAG.sub("", text)
    text = _MARKUP.sub(" ", text)

    sentences: list[str] = []
    for raw in text.split("\n"):
        line = raw.strip()
        if not line or _TABLE_SEP.match(line) or _HR.match(line):
            sentences.append("")
            continue
        row = _table_row(line)
        if row is not None:
            line = row
        line = _HEADING.sub("", line)
        line = _QUOTE.sub("", line)
        line = _BULLET.sub("", line)
        sentences.append(line)

    # Join lines: blank lines / list items become sentence breaks.
    out: list[str] = []
    for line in sentences:
        if not line:
            continue
        if out and out[-1][-1:] not in ".!?:;,":
            out[-1] += "."
        out.append(line)
    text = " ".join(out)

    for _ in range(2):  # nested emphasis
        text = _EMPHASIS.sub(lambda m: m.group(2), text)
    text = _EMOJI.sub("", text)
    text = text.replace("|", " ")
    text = _SPACES.sub(" ", text)
    text = re.sub(r"\s+([.,!?;:])", r"\1", text)
    text = re.sub(r"([.!?])\.+", r"\1", text)
    text = drop_offers(say_as(text, pronunciations))
    return unsay_wake_word(text) if unsay_name else text


# The wake word's name, said aloud by the speaker itself, wakes it: microWakeWord on an Echo (echo-dot-assist)
# keeps listening while the Echo speaks and has no echo suppression for its own voice. Seen on an Echo Show 5:
# "...the latest Hermes Agent release..." started a new turn in the middle of the reply. The spoken text says
# something else; the screen keeps the real words.
_NAME_SWAPS = (
    (re.compile(r"\b(?:hey|okay|ok) hermes\b", re.IGNORECASE), "the wake word"),
    (re.compile(r"\bhermes voice\b", re.IGNORECASE), "the voice setup"),
    # after "the", "latest", ... just "agent": "the latest Hermes Agent release" -> "the latest agent release"
    (
        re.compile(
            r"\b(the|this|that|a|an|latest|newest|new|old|your|my|our)\s+hermes(?:\s+agent)?\b", re.IGNORECASE
        ),
        r"\1 agent",
    ),
    (re.compile(r"\bhermes agent\b", re.IGNORECASE), "the agent"),
    (re.compile(r"\bhermes(?:['\u2019]s|['\u2019])", re.IGNORECASE), "the agent's"),
    (re.compile(r"\bhermes\b", re.IGNORECASE), "the agent"),
)


def unsay_wake_word(text: str) -> str:
    """Replace the assistant's own name in text that will be spoken (see _NAME_SWAPS)."""
    for pattern, spoken in _NAME_SWAPS:
        text = pattern.sub(spoken, text)
    # "the agent" at the start of a sentence gets its capital back.
    return re.sub(
        r"(^|[.!?]\s+)(the (?:agent|voice setup|wake word))",
        lambda m: m.group(1) + m.group(2)[0].upper() + m.group(2)[1:],
        text,
    )


# Sentence ends and paragraph breaks. Single line breaks are left to clean_for_voice, which
# joins list items and table rows into sentences. A month's abbreviation ("Dec. 4") doesn't end a sentence.
_BOUNDARY = re.compile(r"(?:" + "".join(rf"(?<!\b{abbr})" for abbr in _MONTHS) + r"\.|[!?])(?=\s)|\n\s*\n")


class VoiceChunker:
    """Collect streamed text and hand it on in whole sentences.

    TTS gets complete sentences, and markdown is cleaned per sentence. Pieces carry no
    surrounding spaces; the caller joins them. Text inside an open code
    fence is held back until the fence closes (it is then dropped by the cleanup), and so is text after an
    open "[" until it closes (it may be markup, _MARKUP). With cleanup off,
    text is passed on unchanged as it arrives.
    """

    def __init__(self, cleanup: bool, unsay_name: bool = True, pronunciations: SayAs = ()) -> None:
        """Initialize."""
        self._cleanup = cleanup
        self._unsay_name = unsay_name
        self._pronunciations = pronunciations
        self._buf = ""

    def _emit(self, text: str) -> str:
        cleaned = clean_for_voice(text, self._unsay_name, self._pronunciations)
        if cleaned and text.rstrip(" \t").endswith("\n") and cleaned[-1] not in ".!?:;,":
            cleaned += "."  # a heading or list item before a paragraph break
        return cleaned

    def feed(self, text: str) -> str:
        """Add streamed text; return what is ready to be spoken ('' if nothing yet)."""
        if not self._cleanup:
            return text
        self._buf += text
        searchable = self._buf
        if self._buf.count("```") % 2:
            searchable = self._buf[: self._buf.rindex("```")]
        if (start := searchable.rfind("[")) > searchable.rfind("]"):
            searchable = searchable[:start]  # an open bracket may be markup (_MARKUP): wait for it to close
        cut = 0
        for match in _BOUNDARY.finditer(searchable):
            cut = match.end()
        if not cut:
            return ""
        ready, self._buf = self._buf[:cut], self._buf[cut:].lstrip(" ")
        return self._emit(ready)

    def flush(self) -> str:
        """Return whatever is left."""
        ready, self._buf = self._buf, ""
        return self._emit(ready)
