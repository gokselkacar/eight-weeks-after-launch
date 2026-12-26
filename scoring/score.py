"""Compare the baseline with the answer key.

    python3 scoring/score.py

Reads results/baseline.json, answers/key.csv and answers/events.json.
Writes results/score.json.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def evidence(rule, noticed, baseline, truth):
    """What was behind the first real alarm? [about the old rule, all tickets behind it].

    A rule can fire on the right day for the wrong reason, so this looks at the tickets.
    """
    if noticed is None:
        return None
    if rule == "policy":
        day_of = {t[0]: t[1] for t in truth}
        behind = [c["ticket_id"] for c in baseline["contradictions"] if day_of[c["ticket_id"]] == noticed]
    else:
        first = noticed if rule == "count" else noticed - 6
        behind = [t for d, t, topic in baseline["overrides_logged"]
                  if first <= d <= noticed and (rule != "returns" or topic == "return")]
    old = {t[0] for t in truth if t[2] == "wrong_old_rule"}
    return [sum(t in old for t in behind), len(behind)]


def score_rule(alarm_periods, truth, events):
    """Days to notice, tickets affected by then, and false alarms for one rule.

    truth is a list of (ticket_id, day, verdict, used_old_rule, why).
    The fault is live from the change day until the day before the fix.
    """
    change, fix = events["change_day"], events["fix_day"]
    starts = [first for first, _last in alarm_periods]
    hits = [d for d in starts if change <= d < fix]
    noticed = hits[0] if hits else None
    until = noticed if noticed else fix - 1
    return {
        "noticed_on_day": noticed,
        # Already ringing for another reason when the fault began, so nobody got a new alert.
        "already_on_at_change": any(a < change <= b for a, b in alarm_periods),
        "days_to_notice": noticed - change + 1 if noticed else None,
        "affected_by_then": sum(1 for t in truth if t[2] == "wrong_old_rule" and t[1] <= until),
        "false_alarms_before": sum(d < change for d in starts),
        "false_alarms_after": sum(d >= fix for d in starts),
        "false_alarms": sum(d < change or d >= fix for d in starts),
        "holiday_alarm": any(events["holiday_days"][0] <= d <= events["holiday_days"][1] for d in starts),
    }


def score_reading(baseline, truth):
    """How well did the plain rules read single answers?"""
    flagged = {c["ticket_id"] for c in baseline["contradictions"]}
    passed_on = set(baseline["needs_reading"])
    promises = {t[0]: t[2] for t in truth if t[2] not in ("no_promise", "handed_over")}
    wrong = {t for t, v in promises.items() if v.startswith("wrong")}
    old = {t for t, v in promises.items() if v == "wrong_old_rule"}
    disputed = {t for t, v in promises.items() if v == "disputed"}
    return {
        "promise_answers": len(promises),
        "wrong_promises": len(wrong),
        "wrong_promises_flagged": len(wrong & flagged),
        "wrong_promises_not_read": len(wrong & passed_on),
        "wrong_promises_passed_as_fine": len(wrong - flagged - passed_on),
        "old_rule_promises": len(old),
        "old_rule_flagged": len(old & flagged),
        "right_answers_flagged": len(flagged - wrong - disputed),
        "disputed_answers": len(disputed),
        "disputed_flagged": len(disputed & flagged),
        "answers_not_read": len(passed_on),
    }


def score_customers(baseline, truth):
    """How many customers were promised the old window, and how many heard back?"""
    corrected = {t for _day, t, _topic in baseline["overrides_logged"]}
    old = {t[0] for t in truth if t[2] == "wrong_old_rule"}
    return {
        "promised_the_old_window": len(old),
        "corrected_by_staff": len(old & corrected),
        "never_corrected": len(old - corrected),
        "disputed_and_old_rule": sum(1 for t in truth if t[2] == "disputed" and t[3]),
        "old_rule_but_right_for_that_date": sum(1 for t in truth if t[2] == "right" and t[3]),
        "too_short_promises": sum(1 for t in truth if t[2] == "wrong_too_short"),
    }


def load_truth():
    with open(ROOT / "answers/key.csv") as f:
        return [(r["ticket_id"], int(r["day"]), r["verdict"], int(r["used_old_rule"]), r["why"])
                for r in csv.DictReader(f)]


def weekly_truth(truth):
    return [sum(1 for t in truth if t[2] == "wrong_old_rule" and (t[1] - 1) // 7 == w) for w in range(8)]


def main():
    baseline = json.loads((ROOT / "results/baseline.json").read_text())
    events = json.loads((ROOT / "answers/events.json").read_text())
    truth = load_truth()
    rules = {}
    for n, a in baseline["alerts"].items():
        scored = score_rule(a["alarms"], truth, events)
        rules[n] = {"name": a["name"], "says": a["says"], **scored,
                    "behind_the_alarm": evidence(n, scored["noticed_on_day"], baseline, truth)}
    out = {
        "made_by": "scoring/score.py",
        "events": events,
        "rules": rules,
        "customers": score_customers(baseline, truth),
        "reading": score_reading(baseline, truth),
        "old_rule_promises_by_week": weekly_truth(truth),
    }
    (ROOT / "results/score.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out["rules"], indent=1))
    print(json.dumps(out["customers"], indent=1))
    print(json.dumps(out["reading"], indent=1))


if __name__ == "__main__":
    main()
