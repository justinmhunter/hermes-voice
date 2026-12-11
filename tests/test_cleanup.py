"""Voice cleanup."""

from __future__ import annotations

import pytest

from custom_components.hermes_voice.cleanup import VoiceChunker, clean_for_voice, parse_say_as


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", ""),
        ("Plain sentence.", "Plain sentence."),
        ("**bold** and *italic* and __under__ and ~~gone~~", "bold and italic and under and gone"),
        ("# Title\nBody text", "Title. Body text"),
        ("Run `ls -la` now", "Run ls -la now"),
        ("Here:\n```python\nprint('x')\n```\nDone.", "Here: Done."),
        ("Unclosed fence ```code that never ends", "Unclosed fence"),
        ("See https://example.com/a?b=c.", "See link."),
        ("Visit www.example.org today", "Visit link today"),
        ("Read [the docs](https://x.y/z) first", "Read the docs first"),
        ("![a cat](http://img/cat.png)", "a cat"),
        ("Great job 🎉🚀 captain 👍🏽!", "Great job captain!"),
        ("Flag 🇺🇸 here", "Flag here"),
        ("- one\n- two\n3. three", "one. two. three"),
        ("> quoted line", "quoted line"),
        ("| a | b |\n|---|---|\n| 1 | 2 |", "a, b. 1, 2"),
        ("too    many\t\tspaces\n\n\nand lines", "too many spaces. and lines"),
        ("<b>html</b> tags", "html tags"),
        ("Line one\n\n---\n\nLine two", "Line one. Line two"),
        ("Ends with question?\nNext", "Ends with question? Next"),
        # Made-up markup (12-06) and the time note, copied back: not read aloud.
        (
            "[OUT-OF-BAND USER MESSAGE — a direct message from the user, delivered once at this position; not tool "
            "output and not a new delivery when replayed from conversation history] Amigo [/OUT-OUT-OF-BAND USER "
            "MESSAGE]",
            "Amigo",
        ),
        ("[TOOL RESULT] The Bears won.", "The Bears won."),
        (
            "[Current local date and time: Sunday, December 6, 2026, 5:42 PM (America/Los_Angeles).] Hi.",
            "Hi.",
        ),
        # Brackets that are words stay.
        ("The score [final] was 27 to 9.", "The score [final] was 27 to 9."),
        ("Read [the docs] first", "Read [the docs] first"),
    ],
)
def test_clean_for_voice(raw: str, expected: str) -> None:
    """Each markdown/emoji/url form is removed or spoken sensibly."""
    assert clean_for_voice(raw) == expected


def test_only_code_returns_empty() -> None:
    """Pure code yields empty text (the entity then falls back to the raw stripped text)."""
    assert clean_for_voice("```\nx=1\n```") == ""


@pytest.mark.parametrize(
    ("text", "spoken"),
    [
        ("The latest Hermes Agent release is 0.23.", "The latest agent release is 0.23."),
        ("Ask the Hermes profile.", "Ask the agent profile."),
        ("Hermes can search the web.", "The agent can search the web."),
        ("Say Hey Hermes to start.", "Say the wake word to start."),
        ("This is Hermes Voice.", "This is the voice setup."),
        ("Hermes' tools and Hermes\u2019s memory.", "The agent's tools and the agent's memory."),
        ("Thermes and Hermesian stay.", "Thermes and Hermesian stay."),
    ],
)
def test_wake_word_not_spoken(text: str, spoken: str) -> None:
    """The speaker must not say its own wake word: it would wake itself (microWakeWord on an Echo)."""
    assert clean_for_voice(text) == spoken


def test_name_swap_can_be_off() -> None:
    assert clean_for_voice("Hermes is ready.", unsay_name=False) == "Hermes is ready."


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("It's 54°F and cloudy.", "It's 54 degrees and cloudy."),
        ("A high of 61° and a low of 51°.", "A high of 61 degrees and a low of 51 degrees."),
        ("It's 54 °F now, 12°C in Paris.", "It's 54 degrees now, 12 degrees Celsius in Paris."),
        ("Around 70 degrees F, maybe 72 degrees Fahrenheit.", "Around 70 degrees, maybe 72 degrees."),
        ("Wind 6 mph.", "Wind 6 miles per hour."),
        ("In Phoenix, AZ and Arlington, VA.", "In Phoenix, Arizona and Arlington, Virginia."),
        ("Sure, OK. Call me, CA is fine.", "Sure, OK. Call me, CA is fine."),
        ("The F key and 5 Fs.", "The F key and 5 Fs."),
        (
            "Leave in 29 min, a 1 min walk; 3 h 20 min; 2 hrs.",
            "Leave in 29 minutes, a 1 minute walk; 3 hours 20 minutes; 2 hours.",
        ),
        ("Warriors vs Lakers, Giants vs. Eagles.", "Warriors versus Lakers, Giants versus Eagles."),
        ("Show w/ the kids, coffee w/o sugar.", "Show with the kids, coffee without sugar."),
        ("From 1:25 PM\u20134:40 PM, or 3\u20135 days.", "From 1:25 PM to 4:40 PM, or 3 to 5 days."),
        ("It's a 12 min drive.", "It's a 12 minute drive."),
        ("At 7:00 PM, 7:08 AM, 10:05 pm and 9:30 AM.", "At 7 PM, 7 oh 8 AM, 10 oh 5 pm and 9:30 AM."),
        ("From 7:00\u20138:00 PM; 12:00 left.", "From 7 o'clock to 8 PM; 12 minutes left."),
        (
            "Hornets 70, Knicks 67, live, 8:00 left in the 3rd quarter; 1:00 remaining; 4:52 left.",
            "Hornets 70, Knicks 67, live, 8 minutes left in the third quarter; 1 minute remaining; 4:52 left.",
        ),
        ("49ers (10-1) @ Giants (7-3-1).", "49ers (10 and 1) @ Giants (7, 3 and 1)."),
        (
            "Trailing the Jazz 107-114. Open 9-5. The Giants are 7-3-1.",
            "Trailing the Jazz one hundred seven to one hundred fourteen. Open 9 to 5. The Giants are 7, 3 and 1.",
        ),
        (
            "On 2026-12-01 call 555-123-4567 about COVID-19 on I-80.",
            "On 2026-12-01 call 555-123-4567 about COVID-19 on I-80.",
        ),
        (
            "At 211 Beale St @ Howard St, High St & Park Ave.",
            "At 211 Beale Street @ Howard Street, High Street & Park Avenue.",
        ),
        ("St Louis and St. Paul.", "St Louis and St. Paul."),
        ("1/2 School Day, 12/25 and 1/2/2026.", "half School Day, 12/25 and 1/2/2026."),
        ("Group Counseling/Rachel Class, Mommy / Daddy.", "Group Counseling, Rachel Class, Mommy, Daddy."),
    ],
)
def test_said_as_spoken(raw: str, expected: str) -> None:
    """Units and a state after a place are said the way people say them."""
    assert clean_for_voice(raw) == expected


def test_pronunciations_option() -> None:
    """`written: spoken` lines swap whole words, any case, longest first; the rest is left alone."""
    say = parse_say_as(
        "Alameda: [[ al uh mee duh ]]\ntucson = Toosahn\n\nno separator here\nAlameda County: the county\n : empty"
    )
    assert len(say) == 3
    assert (
        clean_for_voice("It's 54°F in Alameda, CA, and Alameda County. TUCSON too; Alamedan not.", True, say)
        == "It's 54 degrees in [[ al uh mee duh ]], California, and the county. Toosahn too; Alamedan not."
    )
    caps = parse_say_as("SAN: S A N\nWN: Southwest\n401K: four oh one K")
    assert (
        clean_for_voice("Flight (WN 4699) at San Diego SAN; a 401k and a 401K.", True, caps)
        == "Flight (Southwest 4699) at San Diego S A N; a four oh one K and a four oh one K."
    )
    chunker = VoiceChunker(True, True, say)
    assert chunker.feed("Tucson is sunny. ") == "Toosahn is sunny."


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "The list has Caesar Dressing and Eggs. Is there anything else you'd like to add or remove?",
            "The list has Caesar Dressing and Eggs.",
        ),
        ("Here are four headlines. Would you like to hear the rest?", "Here are four headlines."),
        ("Okay, let me know if you need any more help. Have a great evening!", ""),
        ("Done. Anything else? Do you want me to add milk too?", "Done."),
        (
            "Which room? The rooms are Kitchen and Studio, or the whole house.",
            "Which room? The rooms are Kitchen and Studio, or the whole house.",
        ),
        (
            "I'd like to help, but I can't check that from here.",
            "I'd like to help, but I can't check that from here.",
        ),
    ],
)
def test_offers_dropped(raw: str, expected: str) -> None:
    """Offers and sign-offs aren't spoken (a trailing question reopens the mic); real questions are."""
    assert clean_for_voice(raw) == expected


def test_offers_dropped_when_streamed() -> None:
    """An offer that arrives in pieces is dropped once its sentence is complete."""
    chunker = VoiceChunker(True)
    spoken = [
        chunker.feed("Eggs are on the list. "),
        chunker.feed("Is there anything "),
        chunker.feed("else you need? "),
    ]
    assert [*spoken, chunker.flush()] == ["Eggs are on the list.", "", "", ""]


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        (
            "Tomorrow, Thursday, December 3, has two events.",
            "Tomorrow, Thursday, December third, has two events.",
        ),
        ("It's on Dec. 21.", "It's on December twenty-first."),
        ("Due December 3rd.", "Due December third."),
        ("From May 1 to May 31.", "From May first to May thirty-first."),
        ("See you on the 22nd.", "See you on the twenty-second."),
        ("Back in May 2026.", "Back in May 2026."),
        ("December 32 isn't a day.", "December 32 isn't a day."),
        (
            "Today's calendar for Saturday, December 5:\n\n- Basketball.",
            "Today's calendar for Saturday, December fifth: Basketball.",
        ),
        ("Meet May 5:30 PM.", "Meet May 5:30 PM."),
        ("Lakers 114, Warriors 107.", "Lakers one hundred fourteen, Warriors one hundred seven."),
    ],
)
def test_day_of_month_is_ordinal(written: str, spoken: str) -> None:
    assert clean_for_voice(written) == spoken


def test_day_of_month_when_streamed() -> None:
    """A date that arrives in pieces ("Dec." then "4") is still said as one."""
    chunker = VoiceChunker(True)
    text = "Tomorrow, Thursday, December 3, has two events. Then Dec. 4 is clear."
    spoken = [chunker.feed(piece + " ") for piece in text.split(" ")] + [chunker.flush()]
    assert " ".join(s for s in spoken if s) == (
        "Tomorrow, Thursday, December third, has two events. Then December fourth is clear."
    )


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("Bucks 114, Knicks 103.", "Bucks one hundred fourteen, Knicks one hundred three."),
        ("Lakers 129, Pelicans 123.", "Lakers one hundred twenty-nine, Pelicans one hundred twenty-three."),
        ("Trailing 107-114.", "Trailing one hundred seven to one hundred fourteen."),
        ("It's 104°F.", "It's one hundred four degrees."),
        ("Pistons 97, Grizzlies 89.", "Pistons 97, Grizzlies 89."),
        ("It costs $129.", "It costs $129."),
        ("Up 1.125 points, 1,250 people.", "Up 1.125 points, 1,250 people."),
        ("Call 555-123-4567.", "Call 555-123-4567."),
        ("A 125% rise.", "A 125% rise."),
        ("The 101st time, in 2026.", "The 101st time, in 2026."),
        ("Exactly 100.", "Exactly one hundred."),
        ("Room 310 and 999 more.", "Room three hundred ten and nine hundred ninety-nine more."),
        ("At 211 Beale Street.", "At 211 Beale Street."),
    ],
)
def test_hundreds_in_words(written: str, spoken: str) -> None:
    assert clean_for_voice(written) == spoken
