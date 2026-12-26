"""Run the plain-rules checks on one database and write the results.

    python3 checks/run_baseline.py
    python3 checks/run_baseline.py --db data/frozen/shop.db --out results/baseline.json

It opens the database read-only. It never opens the answers/ folder.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import alert_rules
from read_answers import read_promise


def sql(name):
    return (HERE / name).read_text()


def rows(con, query):
    cur = con.execute(query)
    names = [c[0] for c in cur.description]
    return [dict(zip(names, r)) for r in cur]


def prepare(con):
    """Read every promise once, then let SQL do the comparing and counting."""
    con.execute("CREATE TEMP TABLE promises (ticket_id TEXT PRIMARY KEY, status TEXT, promised_last_day TEXT)")
    answers = con.execute("""
        SELECT ticket_id, answer, ordered_on, received_on FROM tickets JOIN decisions USING (ticket_id)
        WHERE action = 'answered' AND topic IN ('return', 'faulty')""").fetchall()
    con.executemany("INSERT INTO promises VALUES (?, ?, ?)",
                    [(tid, *read_promise(answer, ordered, received)) for tid, answer, ordered, received in answers])
    con.executescript(sql("1_compare_answers.sql"))
    con.executescript(sql("2_daily.sql"))


def run(con):
    prepare(con)
    daily = rows(con, "SELECT * FROM daily ORDER BY day")
    return {
        "made_by": "checks/run_baseline.py, plain rules, no AI",
        "weekly": rows(con, sql("3_weekly_quality.sql")),
        "daily": daily,
        "normal_override_share": round(alert_rules.normal_share(daily), 4),
        "alerts": {name: {**rule, "says": rule["says"].format(rule["setting"]),
                          "alarms": alert_rules.alarms(name, rule["setting"], daily)}
                   for name, rule in alert_rules.RULES.items()},
        "where": rows(con, sql("4_where.sql")),
        "readings": {r["result"]: r["n"] for r in rows(
            con, "SELECT result, COUNT(*) AS n FROM compared GROUP BY result ORDER BY result")},
        "contradictions": rows(con, """
            SELECT ticket_id, received_on, channel, ordered_on, promised_last_day, allowed_last_day, result
            FROM compared WHERE result IN ('too long', 'too short') ORDER BY ticket_id"""),
        "needs_reading": [r["ticket_id"] for r in rows(con, """
            SELECT ticket_id FROM compared WHERE result IN ('unclear', 'not read') ORDER BY ticket_id""")],
        "overrides_logged": [[r["day"], r["ticket_id"], r["topic"]] for r in rows(con, """
            SELECT day, ticket_id, topic FROM corrections JOIN tickets USING (ticket_id)
            JOIN daily ON day_date = corrected_on
            ORDER BY day, ticket_id""")],
        "still_open": [r["ticket_id"] for r in rows(con, sql("5_still_open.sql"))],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data/frozen/shop.db"))
    ap.add_argument("--out", default=str(ROOT / "results/baseline.json"))
    args = ap.parse_args()
    con = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    result = run(con)
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n")
    print("Week  tickets  handed over  overridden  too long  too short  could not read")
    for w in result["weekly"]:
        print(f"{w['week']:>4}{w['tickets']:>9}{w['handover_pct']:>12}%{w['override_pct']:>11}%"
              f"{w['too_long']:>10}{w['too_short']:>11}{w['rules_could_not_read']:>16}")
    for a in result["alerts"].values():
        print(f"{a['name']:<18}alarm days {a['alarms']}")


if __name__ == "__main__":
    main()
