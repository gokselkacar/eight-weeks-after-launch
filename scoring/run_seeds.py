"""Repeat the whole test on many seeds, so one lucky draw cannot decide the result.

    python3 scoring/run_seeds.py                 # reporting seeds 101 to 130
    python3 scoring/run_seeds.py --dev           # seeds 1 to 10, used while building

Each seed gets its own in-memory database and its own truth. The checks see only the
database. Writes results/seeds.json (reporting seeds only).
"""
import json
import sqlite3
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for folder in ("data", "checks", "answers", "scoring"):
    sys.path.insert(0, str(ROOT / folder))
import alert_rules
import generate
import run_baseline
import scenario
from make_key import EVENTS
from score import evidence, score_reading, score_rule, weekly_truth

DEV, REPORT = range(1, 11), range(101, 131)


def one_seed(seed, settings, **changes):
    con = sqlite3.connect(":memory:")
    generate.fill(con, generate.tables_for(seed, **changes))
    baseline = run_baseline.run(con)
    con.close()
    truth = scenario.simulate(seed, **changes)[3]
    tried = {}
    for rule, values in settings.items():
        for value in values:
            periods = alert_rules.alarms(rule, value, baseline["daily"])
            scored = score_rule(periods, truth, EVENTS)
            tried[f"{rule}:{value}"] = {
                **scored, "starts": [p[0] for p in periods],
                "behind_the_alarm": evidence(rule, scored["noticed_on_day"], baseline, truth)}
    return {"seed": seed, "tickets": sum(w["tickets"] for w in baseline["weekly"]),
            "override_pct": [w["override_pct"] for w in baseline["weekly"]],
            "old_rule_by_week": weekly_truth(truth),
            "reading": score_reading(baseline, truth), "rules": tried}


def spread(values):
    v = sorted(values)
    return {"lowest": v[0], "median": statistics.median(v), "highest": v[-1]} if v else None


def summarise(runs, key):
    r = [x["rules"][key] for x in runs]
    return {
        "runs": len(r),
        "noticed_before_fix": sum(x["noticed_on_day"] is not None for x in r),
        "days_to_notice": spread([x["days_to_notice"] for x in r if x["noticed_on_day"]]),
        "affected_by_then": spread([x["affected_by_then"] for x in r]),
        "false_alarms": spread([x["false_alarms"] for x in r]),
        "false_alarms_total": sum(x["false_alarms"] for x in r),
        "false_alarms_before_total": sum(x["false_alarms_before"] for x in r),
        "runs_already_on_at_change": sum(x["already_on_at_change"] for x in r),
        "runs_noticed_by_luck": sum(x["behind_the_alarm"] is not None and x["behind_the_alarm"][0] == 0 for x in r),
        "runs_with_holiday_alarm": sum(x["holiday_alarm"] for x in r),
    }


def table(summary):
    def low_mid_high(x):
        return f"{x['lowest']} / {x['median']:g} / {x['highest']}" if x else "-"
    print(f"{'rule':<14}{'noticed':>8}{'days':>16}{'affected':>16}{'false per run':>15}"
          f"{'holiday':>9}{'by luck':>9}{'already on':>12}")
    for key, s in summary.items():
        print(f"{key:<14}{s['noticed_before_fix']:>5}/{s['runs']}{low_mid_high(s['days_to_notice']):>16}"
              f"{low_mid_high(s['affected_by_then']):>16}{s['false_alarms_total'] / s['runs']:>15.1f}"
              f"{s['runs_with_holiday_alarm']:>9}{s['runs_noticed_by_luck']:>9}{s['runs_already_on_at_change']:>12}")


def main():
    dev = "--dev" in sys.argv
    seeds = DEV if dev else REPORT
    runs = [one_seed(s, alert_rules.SETTINGS_TRIED) for s in seeds]
    summary = {k: summarise(runs, k) for k in runs[0]["rules"]}
    table(summary)
    chosen = {n: f"{n}:{r['setting']}" for n, r in alert_rules.RULES.items()}
    staff = {}
    for share in (0.25, 0.5, 0.75, 1.0):
        again = [one_seed(s, alert_rules.SETTINGS_TRIED, wrong_promise_override=share) for s in seeds]
        staff[str(share)] = {k: summarise(again, k) for k in again[0]["rules"]}
        print(f"\nIf staff correct {share:.0%} of wrong promises")
        table({k: s for k, s in staff[str(share)].items() if k in chosen.values()})
    if dev:
        print("\nDevelopment seeds only. Nothing was written.")
        return
    out = {"made_by": "scoring/run_seeds.py", "seeds": [seeds[0], seeds[-1]], "events": EVENTS,
           "chosen": chosen,
           "summary": summary, "if_staff_correct": staff,
           "weekly_override_pct": [spread([r["override_pct"][w] for r in runs]) for w in range(8)],
           "weekly_old_rule": [spread([r["old_rule_by_week"][w] for r in runs]) for w in range(8)],
           "reading_total": {k: sum(r["reading"][k] for r in runs) for k in runs[0]["reading"]},
           "runs": runs}
    (ROOT / "results/seeds.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
