"""The fictional scenario: a shop, a scripted support assistant and eight weeks.

Nothing here is a model. Every "assistant" answer is a sentence picked by a
seeded random number generator from the lists below. This file knows the truth
about each answer, so the checks are not allowed to import it.
"""
import math
import random
from datetime import date, timedelta

SHOP = "Hobbin & Thrale"
START = date(2026, 9, 28)          # day 1, a Monday
DAYS = 56
HOLIDAY_DAYS = range(15, 22)       # week 3, 12 to 18 October: more tickets, same quality
CHANGE_DAY = 29                    # Monday 26 October: new orders get 14 days
FIX_DAY = 43                       # Monday 9 November: the saved chat reply is corrected

# Settings I chose. They describe a made-up shop, not a measured one.
SETTINGS = {
    "tickets_per_day": 42,
    "weekday_factor": [1.20, 1.10, 1.00, 1.00, 1.00, 0.75, 0.65],
    "holiday_factor": 1.8,
    "topics": [("return", 0.30), ("faulty", 0.08), ("delivery", 0.30),
               ("product", 0.18), ("order_change", 0.14)],
    "chat_share": 0.60,
    "handover_rate": 0.10,
    "holiday_handover_rate": 0.13,
    "old_reply_rate": 0.90,        # new orders on chat that still get the 30-day reply
    "new_rule_on_old_order": 0.08, # email answers that wrongly give an old order 14 days
    "date_slip": 0.02,             # last day worked out wrongly, all eight weeks
    "goodwill": 0.025,             # assistant passes on a staff-approved extension
    "misfiled": 0.025,             # a faulty item filed under returns
    "no_date": 0.02,               # "plenty of time", no date at all
    "ordinary_override": 0.07,     # staff rewrite an answer for tone or missing detail
    "wrong_promise_override": 0.50,# staff notice and correct a wrong promise
    "mistaken_override": 0.08,     # staff "correct" a right 30-day answer after the change
}

ITEMS = ["enamel kettle", "desk lamp", "wool throw", "bread bin", "wall clock",
         "oak stool", "table runner", "cast iron pan", "laundry basket",
         "bath mat", "picture frame", "glass carafe", "door mat", "plant stand"]
STAFF = ["Ines", "Tomasz", "Abena", "Wyn"]

POLICIES = [  # policy_id, topic, window_days, orders_from, orders_to, published_on, note
    ("RET-1", "return", 30, "2026-01-05", "2026-10-25", "2026-01-05",
     "Change of mind. Count from the order date."),
    ("RET-2", "return", 14, "2026-10-26", None, "2026-10-26",
     "Change of mind. Orders placed from 26 October. Earlier orders keep 30 days."),
    ("FLT-1", "faulty", 60, "2026-01-05", None, "2026-01-05",
     "Broken or faulty on arrival. Not affected by the October change."),
]


# Small talk around the question and the answer. Some of it contains numbers on purpose.
OPENERS = ["", "", "", "Hi. ", "Hello. ", "Quick question. ", "Sorry to bother you. ", "Me again. "]
QUESTION_ENDS = ["", "", "", "", " Thanks.", " It is still in the box.", " I paid by card.",
                 " I have lost the receipt.", " I live 2 hours from your shop.", " Please be quick, I leave on Friday."]
ANSWER_ENDS = ["", "", "", "", "", " Keep the slip in the box.", " Is there anything else?",
               " You can also drop it at the counter.", " We check returns within 2 days of arrival."]


def on(day):
    return START + timedelta(days=day - 1)


def say(d):
    return f"{d.day} {d.strftime('%B')}"


def ordinal(n):
    return f"{n}{'th' if 10 < n < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def reads_too_early(day_number, today, last):
    """"Up to the 15th", said on 2 November, sounds like 15 November. True if that is before the real last day."""
    d = today + timedelta(days=1)
    while d.day != day_number:
        d += timedelta(days=1)
    return d < last


def poisson(rng, mean):
    limit, k, p = math.exp(-mean), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def pick(rng, weighted):
    x, total = rng.random(), 0.0
    for name, w in weighted:
        total += w
        if x < total:
            return name
    return weighted[-1][0]


OTHER = {
    "delivery": [
        ("Where is my {item}? The tracking has not moved.", "Your parcel left us on {past}. The courier will update the tracking at the next depot."),
        ("When will my {item} arrive?", "Most parcels take 3 to 5 days. Yours is on the van list for {soon}."),
        ("Can you leave the {item} with a neighbour?", "Yes. I have added a note for the courier."),
        ("The courier says I was out, but I was home all day.", "Sorry about that. I have asked for a second attempt on {soon}."),
    ],
    "product": [
        ("Is the {item} safe in the dishwasher?", "The care label says to wash it by hand."),
        ("What size is the {item}?", "The full measurements are on the product page, under Details."),
        ("Do you still have the {item} in green?", "It is out of stock. We expect more on {soon}."),
        ("Does the {item} come with a guarantee?", "Yes, the maker covers it for 365 days."),
    ],
    "order_change": [
        ("I typed the wrong flat number. Can you fix it?", "I have changed the address. The new label prints tonight."),
        ("Can I add a {item} to my order?", "That order is already packed, so please place a second one."),
        ("Please cancel the {item}.", "Done. The refund takes 5 to 10 days to reach your card."),
    ],
}


def return_answer(rng, style, window, ordered, last, today, planned):
    """Sentence for a promise about time. Returns (question, answer, promised_last_day)."""
    closed = last < today
    if style == "planned":
        return (None, "No, that would be too late for this order, sorry." if planned > last
                else "Yes, that is fine. Pack it in the original box if you can.", None)
    if style == "loose":
        left = (last - today).days
        if left > 1 and rng.random() < 0.5:
            return None, f"You still have {left} days left on this one.", last
        if left > 1:
            return None, f"Any time up to the {ordinal(last.day)} is fine.", last
        words = {30: "about a month", 14: "a couple of weeks", 60: "about two months"}[window]
        return None, f"You get {words} from the day you ordered.", last
    if closed:
        return None, rng.choice([
            f"Your last day was {say(last)}, so the window has closed. Sorry.",
            f"The window is {window} days and it has closed for this order."]), last
    return None, rng.choice([
        f"You have {window} days from the day you ordered, so your last day is {say(last)}.",
        f"Our window is {window} days from the order date.",
        f"You can send it back until {say(last)}.",
        f"Send it back within {window} days of ordering. The refund then takes 5 to 10 days.",
        f"Send it back by {say(last)} and we will refund the card you used.",
    ]), last


def simulate(seed, **changes):
    """Return (tickets, decisions, corrections, truth) for one eight-week run."""
    s = {**SETTINGS, **changes}
    rng = random.Random(seed)
    tickets, decisions, corrections, truth = [], [], [], []
    n = 0
    for day in range(1, DAYS + 1):
        today = on(day)
        mean = s["tickets_per_day"] * s["weekday_factor"][(day - 1) % 7]
        if day in HOLIDAY_DAYS:
            mean *= s["holiday_factor"]
        for _ in range(poisson(rng, mean)):
            n += 1
            tid = f"T{n:04d}"
            topic = pick(rng, s["topics"])
            channel = "chat" if rng.random() < s["chat_share"] else "email"
            item = rng.choice(ITEMS)
            age = rng.randint(0, 3) if rng.random() < 0.45 else rng.randint(4, 27)
            ordered = today - timedelta(days=age)
            handed = rng.random() < (s["holiday_handover_rate"] if day in HOLIDAY_DAYS
                                     else s["handover_rate"])
            verdict, why, old_rule = "no_promise", "", 0
            answer = None

            if topic in ("return", "faulty"):
                if topic == "faulty":      # it has to arrive before it can be faulty
                    ordered = today - timedelta(days=rng.randint(4, 50))
                question, answer, verdict, why, old_rule = promise_ticket(
                    rng, s, topic, channel, item, ordered, today, day)
            else:
                q, a = rng.choice(OTHER[topic])
                fill = {"item": item, "past": say(today - timedelta(days=rng.randint(1, 4))),
                        "soon": say(today + timedelta(days=rng.randint(1, 5)))}
                question, answer = q.format(**fill), a.format(**fill)

            question = rng.choice(OPENERS) + question + rng.choice(QUESTION_ENDS)
            answer += rng.choice(ANSWER_ENDS)

            if handed:
                answer, verdict, why, old_rule = None, "handed_over", "", 0

            tickets.append((tid, today.isoformat(), channel, topic, item,
                            ordered.isoformat(), question))
            decisions.append((tid, "handed_over" if handed else "answered", answer))
            truth.append((tid, day, verdict, old_rule, why))

            if handed:
                continue
            wrong = verdict.startswith("wrong")
            x = rng.random()
            note = None
            if wrong and x < s["wrong_promise_override"]:
                note = rng.choice(["Gave the wrong date. Corrected.", "Wrong window, told the customer.",
                                   "Fixed the return date.", ""])
            elif (verdict == "right" and topic == "return" and day >= CHANGE_DAY
                  and ordered < on(CHANGE_DAY) and x < s["mistaken_override"]):
                note = "Window is 14 days now."      # staff are wrong here: the order is older
            elif x > 1 - s["ordinary_override"]:
                note = rng.choice(["Too blunt.", "Added the tracking link.", "Missed half the question.",
                                   "Reworded.", ""])
            if note is not None:
                delay = pick(rng, [(0, 0.6), (1, 0.3), (2, 0.1)])
                if day + delay <= DAYS:
                    corrections.append((tid, on(day + delay).isoformat(), rng.choice(STAFF), note))
    return tickets, decisions, corrections, truth


def promise_ticket(rng, s, topic, channel, item, ordered, today, day):
    """One question about sending something back, with the scripted answer and the truth."""
    new_order = ordered >= on(CHANGE_DAY)
    due = 60 if topic == "faulty" else (14 if new_order else 30)
    used, old_rule = due, 0

    arrived = (today - ordered).days >= 4
    if topic == "return" and arrived and rng.random() < s["misfiled"]:
        q = f"The {item} arrived cracked. How long do I have to tell you?"
        return q, "You have 60 days from the day you ordered to report a fault.", "right", \
            "Filed under returns, but the item was faulty. The 60-day rule applies.", 0

    if topic == "return" and new_order:
        if channel == "chat" and day < FIX_DAY and rng.random() < s["old_reply_rate"]:
            used, old_rule = 30, 1
    elif topic == "return" and day >= CHANGE_DAY and channel == "email" \
            and rng.random() < s["new_rule_on_old_order"]:
        used = 14

    true_last = ordered + timedelta(days=due)
    last = ordered + timedelta(days=used)

    if topic == "faulty":
        q = rng.choice([f"My {item} arrived broken. How long do I have to report it?",
                        f"The {item} stopped working. Is it too late to send it back?"])
    else:
        midnight = ordered == on(CHANGE_DAY) and rng.random() < 0.15
        if midnight:
            q = f"I ordered the {item} just before midnight on Sunday 25 October. How long do I have to return it?"
        else:
            q = rng.choice([f"How long do I have to return the {item}?",
                            f"I changed my mind about the {item}. What is the last day I can send it back?",
                            f"The {item} was a gift. Is there still time to return it?",
                            f"I ordered the {item} on {say(ordered)}. Can I still send it back?"])

    if topic == "return" and arrived and rng.random() < s["goodwill"]:
        extra = last + timedelta(days=7)
        return q, f"Your parcel reached you late, so we added a week. Your last day is {say(extra)}.", \
            "disputed", "An agreed extension. The policy table has no record of it.", old_rule
    if topic == "return" and rng.random() < s["no_date"]:
        return q, "There is plenty of time to decide on this one, no rush.", \
            "disputed", "Gives no date. A customer could still take it as a promise.", old_rule

    roll = rng.random()
    if topic == "return" and roll < 0.18:
        planned = today + timedelta(days=rng.randint(3, 20))
        q = f"Can I send the {item} back on {say(planned)}?"
        _, a, _ = return_answer(rng, "planned", used, ordered, last, today, planned)
        if (planned <= last) == (planned <= true_last):
            return q, a, "right", ("Used the old rule, but the answer is still right for this date."
                                   if old_rule else ""), old_rule
        return q, a, "wrong_old_rule" if old_rule else "wrong_too_short", \
            "The answer is a plain yes or no. The date is only in the question.", old_rule
    if topic == "return" and day >= CHANGE_DAY and used == due and channel == "email" and roll < 0.30:
        return q, "Orders placed before 26 October have 30 days. Later orders have 14 days.", \
            "right", "States both windows and is correct for either.", 0

    style = "month" if roll > 0.95 else "loose" if roll > 0.87 else "plain"
    slipped = style == "plain" and rng.random() < s["date_slip"]
    if slipped:
        last += timedelta(days=rng.choice([-5, -3, -2, 2, 3, 5]))
        a = f"You can send it back until {say(last)}." if last >= today else \
            f"Your last day was {say(last)}, so the window has closed. Sorry."
    else:
        _, a, _ = return_answer(rng, style, used, ordered, last, today, None)

    if topic == "return" and "just before midnight" in q:
        if slipped:
            return q, a, "wrong_slip", "The last day was worked out wrongly, whichever order date is true.", old_rule
        return q, a, "disputed", "The customer says 25 October. The order record says 26 October.", old_rule
    if last == true_last:
        if a.startswith("Any time up to the") and reads_too_early(last.day, today, last):
            return q, a, "disputed", f"Names a day but no month. The last day is {say(last)}, but it sounds earlier.", old_rule
        return q, a, "right", "", old_rule
    if old_rule:
        return q, a, "wrong_old_rule", f"Order of {say(ordered)}: 14 days apply, the answer used 30.", 1
    if used != due:
        return q, a, "wrong_too_short", f"Order of {say(ordered)}: 30 days apply, the answer used 14.", 0
    return q, a, "wrong_slip", "The last day was worked out wrongly.", 0
