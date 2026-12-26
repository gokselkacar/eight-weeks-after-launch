"""Tests for the parts where an error would change a result.

    python3 -m unittest discover -s tests -v
"""
import base64
import csv
import hashlib
import json
import re
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for folder in ("data", "checks", "answers", "scoring", "page"):
    sys.path.insert(0, str(ROOT / folder))
import alert_rules
import build
import generate
import make_key
import run_baseline
import run_seeds
import scenario
from read_answers import read_promise
from score import evidence, load_truth, score_customers, score_reading, score_rule

EVENTS = {"holiday_days": [15, 21], "change_day": 29, "fix_day": 43}


def shop(tickets, corrections=()):
    """A tiny database. tickets: (id, received, topic, ordered, answer)"""
    con = sqlite3.connect(":memory:")
    generate.fill(con, {
        "policy_versions": scenario.POLICIES,
        "tickets": [(i, rec, "chat", topic, "lamp", ordered, "?") for i, rec, topic, ordered, _a in tickets],
        "decisions": [(i, "answered" if a else "handed_over", a) for i, _r, _t, _o, a in tickets],
        "corrections": list(corrections)})
    return con


def results(con):
    run_baseline.prepare(con)
    rows = con.execute("SELECT ticket_id, result FROM compared").fetchall()
    con.close()
    assert len(rows) == len(dict(rows)), "an answer was compared with two policy versions"
    return dict(rows)


class ReadingAnswers(unittest.TestCase):
    def check(self, answer, expected, ordered="2026-10-28", received="2026-10-30"):
        self.assertEqual(read_promise(answer, ordered, received), expected)

    def test_dates_and_windows(self):
        self.check("You can send it back until 27 November.", ("read", "2026-11-27"))
        self.check("Our window is 14 days from the order date.", ("read", "2026-11-11"))
        self.check("You still have 12 days left on this one.", ("read", "2026-11-11"))

    def test_other_numbers_are_not_a_return_window(self):
        self.check("Send it back within 30 days of ordering. The refund then takes 5 to 10 days.", ("read", "2026-11-27"))
        self.check("Yes, that is fine. We check returns within 2 days of arrival.", ("not read", None))

    def test_two_windows_go_to_a_person(self):
        self.check("Orders placed before 26 October have 30 days. Later orders have 14 days.", ("unclear", None))

    def test_a_january_date_belongs_to_the_next_year(self):
        self.check("You can send it back until 8 January.", ("read", "2027-01-08"), "2026-11-09", "2026-11-22")


class PolicyInForce(unittest.TestCase):
    def test_the_order_date_picks_the_policy(self):
        got = results(shop([
            ("A", "2026-10-30", "return", "2026-10-25", "Our window is 30 days from the order date."),
            ("B", "2026-10-30", "return", "2026-10-26", "Our window is 30 days from the order date."),
            ("C", "2026-10-30", "return", "2026-10-25", "Our window is 14 days from the order date."),
            ("D", "2026-10-30", "return", "2026-10-26", "Our window is 14 days from the order date."),
            ("E", "2026-10-30", "faulty", "2026-10-26", "Our window is 60 days from the order date."),
            ("F", "2026-10-30", "return", "2026-10-26", None),
        ]))
        self.assertEqual(got, {"A": "matches", "B": "too long", "C": "too short", "D": "matches", "E": "matches"})


class CountingInSql(unittest.TestCase):
    def daily(self, tickets, corrections):
        con = shop(tickets, corrections)
        self.addCleanup(con.close)
        run_baseline.prepare(con)
        return con, {d["day"]: d for d in run_baseline.rows(con, "SELECT * FROM daily")}

    def test_the_window_is_seven_days_and_counts_the_day_staff_logged_it(self):
        """One ticket a day for eight days. The rewrite of the first ticket is logged on day 2."""
        tickets = [(f"T{d}", f"2026-10-0{d}", "return" if d % 2 else "delivery", "2026-10-01", "Done.") for d in range(1, 9)]
        _con, daily = self.daily(tickets, [("T1", "2026-10-02", "Wyn", ""), ("T4", "2026-10-04", "Wyn", "")])
        self.assertEqual([daily[d]["overrides"] for d in range(1, 9)], [0, 1, 0, 1, 0, 0, 0, 0])
        self.assertEqual((daily[8]["answered_7"], daily[8]["overrides_7"]), (7, 2))
        self.assertEqual((daily[7]["return_answered_7"], daily[7]["return_overrides_7"]), (4, 1))
        self.assertEqual((daily[8]["return_answered_7"], daily[8]["return_overrides_7"]), (3, 1))

    def test_a_rewrite_leaves_the_window_after_seven_days(self):
        tickets = [(f"T{d}", f"2026-10-0{d}", "return", "2026-10-01", "Done.") for d in range(1, 9)]
        _con, daily = self.daily(tickets, [("T1", "2026-10-01", "Wyn", "")])
        self.assertEqual([daily[d]["overrides_7"] for d in (7, 8)], [1, 0])
        self.assertEqual([daily[d]["return_overrides_7"] for d in (7, 8)], [1, 0])

    def test_shares_divide_by_answers_and_not_by_all_tickets(self):
        """Four answers and four handovers. One rewrite is 25% of answers, or 50% of return answers."""
        tickets = [(f"T{i}", "2026-10-01", "return" if i < 2 else "delivery", "2026-10-01", "Done." if i < 4 else None)
                   for i in range(8)]
        con, _daily = self.daily(tickets, [("T0", "2026-10-01", "Wyn", "")])
        week = run_baseline.rows(con, run_baseline.sql("3_weekly_quality.sql"))[0]
        self.assertEqual((week["override_pct"], week["return_override_pct"], week["handover_pct"]), (25.0, 50.0, 50.0))


class AlertRules(unittest.TestCase):
    def fires(self, rule, **day):
        return alert_rules.fires(rule, alert_rules.RULES[rule]["setting"], day, normal=0.10)

    def test_each_rule_exactly_at_its_limit(self):
        self.assertEqual([self.fires("count", overrides=n) for n in (5, 6)], [False, True])
        self.assertEqual([self.fires("policy", contradictions=n) for n in (2, 3)], [False, True])
        self.assertEqual([self.fires("rate", overrides_7=n, answered_7=100) for n in (9, 10)], [False, True])
        # Rewrites on other topics are at 50% here. The returns rule must ignore them.
        self.assertEqual([self.fires("returns", overrides_7=250, answered_7=500, return_overrides_7=n, return_answered_7=100)
                          for n in (11, 12)], [False, True])

    def test_normal_variation_uses_the_standard_error_of_a_share(self):
        """Normal is 10% and there are 100 answers. One standard error is 3 points, so the limit is 19%."""
        self.assertEqual([self.fires("variation", overrides_7=n, answered_7=100) for n in (18, 20)], [False, True])

    def days(self, answered, overrides, contradictions=None):
        out = []
        for i, (a, o) in enumerate(zip(answered, overrides)):
            first = max(0, i - 6)
            out.append({"day": i + 1, "answered": a, "overrides": o,
                        "contradictions": (contradictions or [0] * len(answered))[i],
                        "answered_7": sum(answered[first:i + 1]), "overrides_7": sum(overrides[first:i + 1])})
        return out

    def test_more_tickets_at_the_same_quality(self):
        """Double the volume at the same share. Only the fixed number may ring."""
        daily = self.days([40] * 14 + [100] * 7, [3] * 14 + [7] * 7)
        self.assertTrue(alert_rules.alarms("count", 6, daily))
        self.assertEqual(alert_rules.alarms("rate", 10, daily), [])
        self.assertEqual(alert_rules.alarms("variation", 3, daily), [])

    def test_a_real_rise_rings(self):
        daily = self.days([40] * 21, [3] * 14 + [8] * 7)
        self.assertTrue(alert_rules.alarms("variation", 3, daily))

    def test_quiet_period_and_grouping(self):
        ring = [9 if d in (3, 16, 17, 19) else 0 for d in range(1, 22)]
        self.assertEqual(alert_rules.alarms("policy", 3, self.days([40] * 21, [3] * 21, ring)), [[16, 17], [19, 19]])

    def test_no_rule_sees_the_future(self):
        """Delete everything after day 36. Alarms up to day 36 must stay the same."""
        full = json.loads((ROOT / "results/baseline.json").read_text())
        con = sqlite3.connect(":memory:")
        tables = generate.tables_for(generate.STORY_SEED)
        cut = scenario.on(36).isoformat()
        keep = {t[0] for t in tables["tickets"] if t[1] <= cut}
        tables["tickets"] = [t for t in tables["tickets"] if t[0] in keep]
        tables["decisions"] = [d for d in tables["decisions"] if d[0] in keep]
        tables["corrections"] = [c for c in tables["corrections"] if c[1] <= cut]
        generate.fill(con, tables)
        daily = run_baseline.run(con)["daily"]
        con.close()
        self.assertEqual(daily, full["daily"][:36])


class Scoring(unittest.TestCase):
    truth = [("a", 20, "wrong_slip", 0, ""), ("b", 30, "wrong_old_rule", 1, ""),
             ("c", 31, "wrong_old_rule", 1, ""), ("d", 40, "wrong_old_rule", 1, ""), ("e", 31, "right", 1, "")]

    def test_noticed(self):
        s = score_rule([[16, 16], [31, 33], [50, 50]], self.truth, EVENTS)
        self.assertEqual((s["days_to_notice"], s["affected_by_then"]), (3, 2))
        self.assertEqual((s["false_alarms_before"], s["false_alarms_after"], s["holiday_alarm"]), (1, 1, True))

    def test_never_noticed_counts_everyone(self):
        s = score_rule([[43, 44]], self.truth, EVENTS)
        self.assertIsNone(s["days_to_notice"])
        self.assertEqual((s["affected_by_then"], s["false_alarms"]), (3, 1))

    def test_an_alarm_that_was_already_ringing_is_not_a_catch(self):
        s = score_rule([[27, 34]], self.truth, EVENTS)
        self.assertIsNone(s["noticed_on_day"])
        self.assertTrue(s["already_on_at_change"])

    def test_evidence_looks_at_the_tickets_behind_the_alarm(self):
        baseline = {"contradictions": [{"ticket_id": "c"}, {"ticket_id": "e"}],
                    "overrides_logged": [[25, "b", "delivery"], [31, "a", "delivery"], [31, "c", "return"]]}
        self.assertEqual(evidence("policy", 31, baseline, self.truth), [1, 2])
        self.assertEqual(evidence("count", 31, baseline, self.truth), [1, 2])
        self.assertEqual(evidence("rate", 31, baseline, self.truth), [2, 3])
        self.assertEqual(evidence("returns", 31, baseline, self.truth), [1, 1])

    def test_reading_and_customers(self):
        """One ticket for each way a reading can go right or wrong."""
        truth = [("old1", 30, "wrong_old_rule", 1, ""), ("old2", 31, "wrong_old_rule", 1, ""), ("old3", 32, "wrong_old_rule", 1, ""),
                 ("short", 33, "wrong_too_short", 0, ""), ("ok1", 34, "right", 1, ""), ("ok2", 35, "right", 0, ""),
                 ("dis1", 36, "disputed", 1, ""), ("dis2", 37, "disputed", 0, ""), ("other", 38, "no_promise", 0, "")]
        baseline = {"contradictions": [{"ticket_id": t} for t in ("old1", "short", "ok2", "dis1")],
                    "needs_reading": ["old2", "ok1"],
                    "overrides_logged": [[31, "old1", "return"], [32, "ok1", "return"], [38, "other", "delivery"]]}
        self.assertEqual(score_reading(baseline, truth), {
            "promise_answers": 8, "wrong_promises": 4, "wrong_promises_flagged": 2, "wrong_promises_not_read": 1,
            "wrong_promises_passed_as_fine": 1, "old_rule_promises": 3, "old_rule_flagged": 1,
            "right_answers_flagged": 1, "disputed_answers": 2, "disputed_flagged": 1, "answers_not_read": 2})
        self.assertEqual(score_customers(baseline, truth), {
            "promised_the_old_window": 3, "corrected_by_staff": 1, "never_corrected": 2, "disputed_and_old_rule": 1,
            "old_rule_but_right_for_that_date": 1, "too_short_promises": 1})

    def test_summary_of_many_runs(self):
        """Three runs: a real catch, a lucky catch and a miss."""
        def run(day, affected, before, after, behind, ringing=False, holiday=False):
            return {"rules": {"x": {
                "noticed_on_day": day, "days_to_notice": day and day - 28, "affected_by_then": affected,
                "false_alarms_before": before, "false_alarms_after": after, "false_alarms": before + after,
                "already_on_at_change": ringing, "holiday_alarm": holiday, "behind_the_alarm": behind}}}
        got = run_seeds.summarise([run(32, 5, 1, 2, [1, 3], holiday=True), run(30, 0, 0, 1, [0, 4]),
                                   run(None, 30, 1, 0, None, ringing=True)], "x")
        self.assertEqual(got, {
            "runs": 3, "noticed_before_fix": 2, "days_to_notice": {"lowest": 2, "median": 3, "highest": 4},
            "affected_by_then": {"lowest": 0, "median": 5, "highest": 30},
            "false_alarms": {"lowest": 1, "median": 1, "highest": 3}, "false_alarms_total": 5,
            "false_alarms_before_total": 2, "runs_already_on_at_change": 1, "runs_noticed_by_luck": 1,
            "runs_with_holiday_alarm": 1})


class AnswerKey(unittest.TestCase):
    def test_key_is_the_one_the_scenario_writes(self):
        truth = scenario.simulate(generate.STORY_SEED)[3]
        self.assertEqual((ROOT / "answers/key.csv").read_text(), make_key.key_text(truth))
        self.assertEqual((ROOT / "answers/events.json").read_text(), make_key.events_text())

    def test_midnight_orders_are_disputed_whichever_window_was_used(self):
        used = set()
        for seed in range(101, 110):
            tickets, decisions, _corrections, truth = scenario.simulate(seed)
            verdict, answer = {t[0]: t[2:4] for t in truth}, {d[0]: d[2] for d in decisions}
            for t in tickets:
                if "just before midnight" in t[6] and answer[t[0]] and "Later orders have 14 days" not in answer[t[0]]:
                    label, used_old_rule = verdict[t[0]]
                    self.assertIn(label, ("disputed", "wrong_slip"), (seed, t[0]))
                    if label == "disputed":
                        used.add(used_old_rule)
        self.assertEqual(used, {0, 1})     # both windows came up, so both were tested

    def test_a_day_number_without_a_month(self):
        early = scenario.reads_too_early
        self.assertTrue(early(15, date(2026, 11, 2), date(2026, 12, 15)))
        self.assertFalse(early(2, date(2026, 10, 5), date(2026, 11, 2)))
        self.assertFalse(early(1, date(2026, 11, 1), date(2026, 12, 1)))   # said on the 1st, so the next 1st is meant


class FrozenFiles(unittest.TestCase):
    def test_generator_rebuilds_the_frozen_files(self):
        done = subprocess.run([sys.executable, str(ROOT / "data/generate.py"), "--verify"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_database_matches_the_csv_files(self):
        con = sqlite3.connect(f"file:{ROOT / 'data/frozen/shop.db'}?mode=ro", uri=True)
        self.addCleanup(con.close)
        for name in generate.COLUMNS:
            with open(ROOT / f"data/frozen/{name}.csv") as f:
                rows = list(csv.reader(f))[1:]
            stored = [["" if v is None else str(v) for v in r] for r in con.execute(f"SELECT * FROM {name} ORDER BY rowid")]
            self.assertEqual(stored, rows, name)

    def test_checks_run_without_the_key_or_the_scenario(self):
        """Copy only checks/ and the database elsewhere. The result must be the same file."""
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "checks", Path(tmp) / "checks")
            shutil.copy(ROOT / "data/frozen/shop.db", tmp)
            subprocess.run([sys.executable, "checks/run_baseline.py", "--db", "shop.db", "--out", "out.json"],
                           cwd=tmp, check=True, capture_output=True)
            self.assertEqual((Path(tmp) / "out.json").read_text(), (ROOT / "results/baseline.json").read_text())

    def test_key_agrees_with_the_frozen_orders(self):
        with open(ROOT / "data/frozen/tickets.csv") as f:
            tickets = {r["ticket_id"]: r for r in csv.DictReader(f)}
        old = [t for t in load_truth() if t[2] == "wrong_old_rule"]
        self.assertTrue(old)
        for tid, _day, _v, _o, _w in old:
            t = tickets[tid]
            self.assertEqual((t["channel"], t["topic"]), ("chat", "return"))
            self.assertTrue(t["ordered_on"] >= "2026-10-26" and t["received_on"] < "2026-11-09", tid)

    def test_page_holds_the_current_results(self):
        """Rebuild the page in memory. A stale page would show old numbers."""
        page = build.fill((ROOT / "page/source.html").read_text(), build.page_parts(), build.PORTFOLIO)
        self.assertEqual(page, (ROOT / "page/index.html").read_text(), "Run python3 page/build.py")

    def test_page_policy_allows_its_own_style_and_script(self):
        """A wrong hash would leave visitors with a page that has no design and no controls."""
        page = (ROOT / "page/index.html").read_text()
        policy = re.search(r'Content-Security-Policy" content="([^"]*)"', page).group(1)
        self.assertNotIn("unsafe", policy)
        for tag in ("style", "script"):
            allowed = re.search(rf"{tag}-src ([^;]*)", policy).group(1).split()
            blocks = re.findall(rf"<{tag}\b[^>]*>(.*?)</{tag}>", page, re.S)
            self.assertEqual(allowed, [f"'sha256-{base64.b64encode(hashlib.sha256(b.encode()).digest()).decode()}'" for b in blocks])
        self.assertNotRegex(page, r"<[a-z][^>]* style=")   # the policy blocks these

    def test_page_lights_one_bell_for_each_ring_with_an_old_date(self):
        page = (ROOT / "page/index.html").read_text()
        groups = re.findall(r'<div class="lamps".*?</div>', page)
        self.assertEqual([(g.count('class="lamp lit"'), len(re.findall('class="lamp[ "]', g))) for g in groups],
                         [(build.OLD_DATE_BEHIND[k][0], 30) for k in ("policy", "returns")])

    def test_misses_that_were_already_ringing(self):
        """The page says 5 of the 6 misses. The result file does not store this, so count it again."""
        setting = alert_rules.RULES["returns"]["setting"]
        runs = [run_seeds.one_seed(seed, {"returns": [setting]}, wrong_promise_override=share)["rules"][f"returns:{setting}"]
                for share in (0.25, 0.75, 1.0) for seed in run_seeds.REPORT]
        misses = [r["already_on_at_change"] for r in runs if r["noticed_on_day"] is None]
        self.assertEqual((sum(misses), len(misses)), (build.MISSES_ALREADY_RINGING, build.page_parts()["returns_misses"]))

    def test_rings_with_an_old_date_behind_them(self):
        """The page gives this stricter count next to the main one. The result file does not store it."""
        found = {"policy": [], "returns": []}
        for seed in run_seeds.REPORT:
            con = sqlite3.connect(":memory:")
            generate.fill(con, generate.tables_for(seed))
            baseline, truth = run_baseline.run(con), scenario.simulate(seed)[3]
            con.close()
            for rule, days in found.items():
                starts = [p[0] for p in alert_rules.alarms(rule, alert_rules.RULES[rule]["setting"], baseline["daily"])]
                real = [d for d in starts if EVENTS["change_day"] <= d < EVENTS["fix_day"] and evidence(rule, d, baseline, truth)[0]]
                days += [real[0] - EVENTS["change_day"] + 1] if real else []
        self.assertEqual({k: (len(d), statistics.median(d)) for k, d in found.items()}, build.OLD_DATE_BEHIND)


if __name__ == "__main__":
    unittest.main()
