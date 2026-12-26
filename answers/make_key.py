"""Write the answer key from the scenario definitions. The checks never read this folder.

    python3 answers/make_key.py
"""
import csv
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "data"))
import scenario
from generate import STORY_SEED

EVENTS = {
    "holiday_days": [min(scenario.HOLIDAY_DAYS), max(scenario.HOLIDAY_DAYS)],
    "change_day": scenario.CHANGE_DAY,
    "fix_day": scenario.FIX_DAY,
    "last_day": scenario.DAYS,
    "dates": {"start": scenario.on(1).isoformat(), "change": scenario.on(scenario.CHANGE_DAY).isoformat(),
              "fix": scenario.on(scenario.FIX_DAY).isoformat()},
}


def key_text(truth):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["ticket_id", "day", "verdict", "used_old_rule", "why"])
    w.writerows(truth)
    return out.getvalue()


def events_text():
    return json.dumps(EVENTS, indent=2) + "\n"


def main():
    truth = scenario.simulate(STORY_SEED)[3]
    (HERE / "key.csv").write_text(key_text(truth))
    (HERE / "events.json").write_text(events_text())
    counts = {}
    for t in truth:
        counts[t[2]] = counts.get(t[2], 0) + 1
    print(counts)


if __name__ == "__main__":
    main()
