"""Write the sentences the cloned voice records: CMU Arctic's phonetically balanced set plus the kinds
of things a home assistant says (weather, scores, lists, timers, dates, times), numbers in words.

Usage: sentences.py <arctic cmuarctic.data> <out.txt>
"""

import random
import re
import sys

ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
TENS = ["_", "_", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
ORD = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth", "twenty-first", "twenty-second", "twenty-third", "twenty-fourth", "twenty-fifth", "twenty-sixth", "twenty-seventh", "twenty-eighth", "twenty-ninth", "thirtieth", "thirty-first"]  # fmt: skip


def words(n: int) -> str:
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    rest = n % 100
    return ONES[n // 100] + " hundred" + (" " + words(rest) if rest else "")


MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEATHER = [
    "sunny",
    "cloudy",
    "partly cloudy",
    "rainy",
    "snowing",
    "foggy",
    "windy",
    "clear",
    "overcast",
    "drizzly",
]
TEAMS = ["Knicks", "Celtics", "Nets", "Lakers", "Warriors", "Heat", "Bulls", "Bucks", "Seventy-Sixers", "Nuggets",
         "Suns", "Mavericks", "Rangers", "Islanders", "Devils", "Yankees", "Mets", "Giants", "Jets", "Red Sox"]  # fmt: skip
ITEMS = ["milk", "eggs", "bread", "butter", "apples", "bananas", "coffee", "orange juice", "paper towels", "cheese",
         "chicken", "rice", "pasta", "tomatoes", "onions", "yogurt", "cereal", "dish soap", "olive oil", "spinach"]  # fmt: skip
EVENTS = ["dentist appointment", "soccer practice", "parent teacher conference", "dinner with the Hendersons",
          "piano lesson", "flight to Chicago", "birthday party", "doctor's appointment", "book club", "haircut"]  # fmt: skip
NAMES = ["Nora", "Sam", "Grandma", "Alex", "Maya", "Ben", "Olivia", "Leo"]


def clock(r: random.Random) -> str:
    h, m = r.randint(1, 12), r.choice([0, 0, 15, 30, 45, 5, 10, 20, 40, 50])
    mm = "" if m == 0 else (" oh " + ONES[m] if m < 10 else " " + words(m))
    return (
        f"{words(h)}{mm} {r.choice(['in the morning', 'in the afternoon', 'in the evening', 'a m', 'p m'])}"
    )


def home(r: random.Random) -> list[str]:
    out = []
    for _ in range(70):
        t, hi, lo = r.randint(5, 95), r.randint(20, 99), r.randint(0, 70)
        out.append(r.choice([
            f"It's {words(t)} degrees and {r.choice(WEATHER)} right now, with a high of {words(hi)}.",
            f"Tomorrow will be {r.choice(WEATHER)}, with a high of {words(hi)} and a low of {words(lo)}.",
            f"Expect a {r.choice(['twenty', 'forty', 'sixty', 'eighty'])} percent chance of rain this {r.choice(['morning', 'afternoon', 'evening'])}.",
            f"On {r.choice(DAYS)} it will be {r.choice(WEATHER)} and around {words(t)} degrees.",
        ]))  # fmt: skip
    for _ in range(80):
        a, b = r.sample(TEAMS, 2)
        x = r.randint(85, 135)
        y = x - r.randint(1, 20)
        out.append(r.choice([
            f"The {a} beat the {b} {words(x)} to {words(y)}.",
            f"The {a} lost to the {b}, {words(x)} to {words(y)}.",
            f"Final score, {a} {words(x)}, {b} {words(y)}.",
            f"The {a} play the {b} tonight at {clock(r)}.",
            f"{r.choice(NAMES)} scored {words(r.randint(10, 45))} points and had {words(r.randint(2, 15))} rebounds.",
            f"The {a} won {words(r.randint(1, 9))} to {words(r.randint(0, 8))}.",
        ]))  # fmt: skip
    for _ in range(70):
        its = r.sample(ITEMS, r.randint(1, 4))
        lst = its[0] if len(its) == 1 else ", ".join(its[:-1]) + " and " + its[-1]
        out.append(r.choice([
            f"The shopping list has {lst}.",
            f"I added {lst} to the shopping list.",
            f"Took {lst} off the shopping list.",
            "The shopping list is empty.",
            f"I'll remind you to {r.choice(['call', 'text', 'pick up'])} {r.choice(NAMES)} at {clock(r)}.",
            f"Your reminders are: {lst}.",
        ]))  # fmt: skip
    for _ in range(60):
        m, s = r.randint(1, 59), r.randint(1, 59)
        out.append(r.choice([
            f"Setting a kitchen timer for {words(m)} minutes.",
            f"Setting a timer for {words(m)} minutes and {words(s)} seconds.",
            f"There are {words(m)} minutes and {words(s)} seconds left on the timer.",
            f"Added {words(r.randint(1, 10))} minutes to the timer.",
            "The kitchen timer is paused.",
            "Timer cancelled.",
            "There's no kitchen timer running.",
            f"Your timer for {words(r.randint(2, 3))} hours is done.",
        ]))  # fmt: skip
    for _ in range(80):
        d = r.randint(1, 31)
        out.append(r.choice([
            f"You have a {r.choice(EVENTS)} on {r.choice(DAYS)}, {r.choice(MONTHS)} {ORD[d - 1]}, at {clock(r)}.",
            f"Today is {r.choice(DAYS)}, {r.choice(MONTHS)} {ORD[d - 1]}.",
            f"{r.choice(NAMES)}'s {r.choice(EVENTS)} is on the {ORD[d - 1]}.",
            f"It's {clock(r)}.",
            f"There's nothing on the calendar for {r.choice(['today', 'tomorrow', 'this weekend', r.choice(DAYS)])}.",
            f"Next up is the {r.choice(EVENTS)}, in {words(r.randint(2, 50))} minutes.",
        ]))  # fmt: skip
    out += [
        "Hello there. What can I do for you?", "Done.", "Okay.", "Sure thing.", "Good morning!", "Good night.",
        "Sorry, I didn't catch that.", "I couldn't reach the frame just now.", "Playing music in the kitchen.",
        "Turning off the lights.", "The music is stopped.", "Turning the volume down.", "You're welcome.",
        "I'm Ilya. I live in the kitchen and keep an eye on things.", "Yes, of course.", "No problem at all.",
        "Here is today's news.", "That's all I have.", "Let me check.", "It's going to be a lovely day, I think.",
    ]  # fmt: skip
    return out


def arctic(path: str) -> list[str]:
    return [m.group(1) for m in re.finditer(r'\(\s*\S+\s+"(.*)"\s*\)', open(path).read())]


def main() -> None:
    r = random.Random(7)
    lines = arctic(sys.argv[1]) + home(r)
    seen, out = set(), []
    for line in lines:
        if line not in seen and "_" not in line:
            seen.add(line)
            out.append(line)
    with open(sys.argv[2], "w") as f:
        f.write("\n".join(out) + "\n")
    print(f"{len(out)} sentences")


if __name__ == "__main__":
    main()
