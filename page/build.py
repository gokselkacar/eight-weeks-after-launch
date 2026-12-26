"""Put the real results into the page.

    python3 page/build.py                  writes page/index.html
    python3 page/build.py --site FOLDER    also writes FOLDER/index.html for the portfolio
                                           site, where "All projects" links to ../

Reads results/*.json, the answer key and the frozen database, and fills source.html.
"""
import argparse
import base64
import hashlib
import json
import re
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

PAGE = Path(__file__).resolve().parent
ROOT = PAGE.parent
sys.path.insert(0, str(ROOT / "scoring"))
sys.path.insert(0, str(ROOT / "checks"))
from alert_rules import SETTINGS_TRIED
from score import load_truth

PORTFOLIO = "https://gokselkacar.github.io/how-i-work/"

# The page uses plainer names than the result files. Order: best result first.
ALARMS = {
    "policy": ("Check the dates", "{} or more answers in one day promise a date that does not match the policy"),
    "returns": ("Rewrites of return answers", "Staff rewrite at least {} of every 100 answers about returns, counted over seven days"),
    "rate": ("Rewrites per 100 answers", "Staff rewrite at least {} of every 100 answers on any topic, counted over seven days"),
    "variation": ("More rewrites than usual",
                  "The share rewritten over seven days exceeds the share in weeks 1 and 2 by more than {} times the usual variation by chance"),
    "count": ("Rewrites in one day", "Staff rewrite {} or more answers in one day"),
}

# Of the misses at a quarter, three quarters and all, how many were already ringing when
# the policy changed? results/seeds.json does not store this, so a test counts it again.
MISSES_ALREADY_RINGING = 5

# A stricter count, also not in results/seeds.json and also counted again by a test: only rings
# with an old date among the answers behind them. (tests noticed, middle day)
OLD_DATE_BEHIND = {"policy": (30, 4), "returns": (25, 4)}

BELL = '<svg class="bell{}" style="--at:{}" data-d="{}" viewBox="0 0 24 24" aria-hidden="true"><use href="#bell"/></svg>'


def load(name):
    return json.loads((ROOT / "results" / name).read_text())


def says(rule, setting):
    text = ALARMS[rule][1].format(setting)
    if setting == 1:
        text = text.replace("1 or more answers in one day promise", "At least 1 answer in one day promises")
        text = text.replace("1 times the", "the")
    if str(setting) == "2":  # a number or text, both occur
        text = text.replace("2 times", "twice")
    return text


def per_run(s):
    return f"{s['false_alarms_total'] / s['runs']:.1f}"


def num(x):
    return f"{x:g}"


def day_name(day, start, short=False):
    d = date.fromisoformat(start) + timedelta(days=day - 1)
    return f"{d.day} {d.strftime('%b' if short else '%B')}"


def plural(n, word):
    return f"{num(n)} {word}{'' if n == 1 else 's'}"


def dial_data(seeds, events):
    """Only what the alarm control needs."""
    keep = ("noticed_before_fix", "days_to_notice", "affected_by_then", "false_alarms_total",
            "false_alarms_before_total", "runs_already_on_at_change")
    return {
        "change": events["change_day"], "fix": events["fix_day"],
        "alarms": {k: {"name": ALARMS[k][0], "says": [says(k, v) for v in SETTINGS_TRIED[k]],
                       "keys": [f"{k}:{v}" for v in SETTINGS_TRIED[k]],
                       "start": [f"{k}:{v}" for v in SETTINGS_TRIED[k]].index(seeds["chosen"][k])} for k in ALARMS},
        "summary": {k: {f: s[f] for f in keep} for k, s in seeds["summary"].items()},
        "runs": {k: [[r["rules"][k]["noticed_on_day"], int(r["rules"][k]["already_on_at_change"]), r["rules"][k]["starts"]]
                     for r in seeds["runs"]] for k in seeds["summary"]},
    }


def alarm_list(seeds):
    def when(k):
        text = says(k, seeds["chosen"][k].split(":")[1])
        return f"Rings {'if' if k == 'variation' else 'when'} {text[0].lower()}{text[1:]}."
    items = {k: f"<li><b>{ALARMS[k][0]}</b><span>{when(k)}</span></li>" for k in ALARMS}
    return items["policy"], "".join(items[k] for k in ALARMS if k != "policy")


def real_ring(baseline, score, k):
    """(day it rings with old dates about, day it rang by luck before the first old date or None)"""
    r = score["rules"][k]
    rang = r["noticed_on_day"]
    if r["behind_the_alarm"][0]:
        return rang, None
    return next(p[0] for p in baseline["alerts"][k]["alarms"] if p[0] > rang), rang


def timeline(baseline, score, old_days, too_short):
    """The first test, from the change to the day before the correction. One column is one day.

    data-d is the day (1 to 14) something appears when the page plays the test."""
    ev = score["events"]
    start, change, fix = ev["dates"]["start"], ev["change_day"], ev["fix_day"]
    slips = "".join(f'<i class="wrong" style="--at:{d - change};--up:{n}" data-d="{d - change + 1}"></i>'
                    for d in sorted(set(old_days)) for n in range(old_days.count(d)))
    rows = [f'<li class="sent"><h3>Old dates sent</h3><div class="track" aria-hidden="true">{slips}</div>'
            f'<div class="said"><p><b id="sent">{len(old_days)} in all</b> <span id="first">The first went out on {day_name(min(old_days), start)}.</span></p></div></li>']
    for k in ALARMS:
        r = score["rules"][k]
        real, luck = real_ring(baseline, score, k)
        bells, text = "", f"<b>{day_name(real, start)}, day {r['days_to_notice']}</b> {plural(r['affected_by_then'], 'old date')} sent by that evening."
        if k == "policy":  # it also flags dates that are wrong in another way
            if [r["behind_the_alarm"], r["affected_by_then"], too_short] != [[2, 3], 2, 1]:
                raise SystemExit("The sentence about the third answer behind the first ring of the date check is no longer true")
            text = (f"<b>{day_name(real, start)}, day {r['days_to_notice']}</b> By then, {r['affected_by_then']} answers gave the old date. "
                    "A third gave too few days for an older order.")
        if luck:
            bells = BELL.format(" luck", luck - change, luck - change + 1)
            text = (f"<b>{day_name(luck, start)}, day {r['days_to_notice']}, early</b> No old date had gone out yet. "
                    f"It rang again on {day_name(real, start)}.")
        bells += BELL.format("", real - change, real - change + 1)
        rows.append(f'<li class="alarm"{f" data-luck={luck - change + 1}" if luck else ""}><h3>{ALARMS[k][0]}</h3><div class="track" aria-hidden="true"><span class="run">'
                    f'<i class="blind" style="--at:0;--for:{real - change}"></i><i class="known" style="--at:{real - change};--for:{fix - real}"></i>'
                    f'</span>{bells}</div><div class="said"><p data-d="{real - change + 1}">{text}</p></div></li>')
    return "".join(rows)


def day_numbers(ev):
    first, n = date.fromisoformat(ev["dates"]["change"]), ev["fix_day"] - ev["change_day"]
    return "".join(f"<span>{(first + timedelta(days=i)).day}</span>" for i in range(n))


def listed(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def play_days(baseline, score, old_days):
    """What the player says on each day: [date, old dates so far, sentence]."""
    ev, out = score["events"], []
    rings = {k: real_ring(baseline, score, k) for k in ALARMS}
    for d in range(ev["change_day"], ev["fix_day"]):
        today, so_far = old_days.count(d), sum(x <= d for x in old_days)
        text = ["The policy changed."] if d == ev["change_day"] else []
        if today:
            text.append(f"Old dates ({today} today, {so_far} so far).")
        else:
            text.append("No old dates today." if so_far else "No old dates yet.")
        lucky, real = ([ALARMS[k][0] for k in ALARMS if rings[k][i] == d] for i in (1, 0))
        if lucky:
            text.append(f"{listed(lucky)} rang before any old date went out.")
        if real:
            text.append(f"{listed(real)} rang.")
        if d == ev["fix_day"] - 1:
            text.append("The shop fixed the reply a day later.")
        out.append([day_name(d, ev["dates"]["start"]), so_far, " ".join(text)])
    return out


def lamps(seeds):
    """One bell for each of the 30 tests, lit when the alarm rang with an old date behind it."""
    out = ""
    for k in ("policy", "returns"):
        s, lit = seeds["summary"][seeds["chosen"][k]], OLD_DATE_BEHIND[k][0]
        runs, dark = s["runs"], s["runs"] - OLD_DATE_BEHIND[k][0]
        # The first ring alone already has an old date behind it in this many tests.
        if not s["noticed_before_fix"] - s["runs_noticed_by_luck"] <= lit <= s["noticed_before_fix"]:
            raise SystemExit("The count of rings with an old date does not fit results/seeds.json")
        bells = "".join(f'<i class="lamp{" lit" if i < lit else ""}"><svg viewBox="0 0 24 24"><use href="#bell"/></svg></i>' for i in range(runs))
        if s["noticed_before_fix"] != runs:
            raise SystemExit("One of the two main alarms no longer rings in every test")
        said = f"{lit} lit up. It still rang in all {runs}." if dark else f"All {lit} bells lit up."
        out += (f'<div class="score"><h3>{ALARMS[k][0]}</h3><p class="count"><b>{lit}</b> of {runs} tests</p>'
                f'<div class="lamps" role="img" aria-label="{runs} bells, one for each test. {said}">{bells}</div><p class="tally">{said}</p></div>')
    return out


def false_alarms(seeds):
    """The rounded number of false alarms in ten tests, the same for both alarms."""
    ten = {round(10 * seeds["summary"][seeds["chosen"][k]]["false_alarms_total"] / seeds["summary"][seeds["chosen"][k]]["runs"])
           for k in ("policy", "returns")}
    if len(ten) != 1:
        raise SystemExit("The two alarms no longer share one number of false alarms")
    return ten.pop()


VERDICT = {
    "policy": "Rang every time, and few old dates went out",
    "returns": "As often, about a day later",
    "rate": "Slower, and missed one test",
    "variation": "Fewest false alarms, but slow. Missed five tests",
    "count": "Fast, but far more false alarms",
}


def bar(value, top, kind):
    return f'<i class="bar {kind}" style="--w:{100 * value / top:.1f}%" aria-hidden="true"></i>'


def result_rows(seeds, keys, notes):
    s = {k: seeds["summary"][keys[k]] for k in ALARMS}
    top_sent = max(x["affected_by_then"]["median"] for x in s.values())
    top_false = max(x["false_alarms_total"] for x in s.values())
    return "".join(
        f'<tr><th scope="row">{ALARMS[k][0]}<small>{notes[k]}</small></th>'
        f'<td data-h="Rang in the two weeks, for any reason. More is better">{x["noticed_before_fix"]} of {x["runs"]} tests</td>'
        f'<td data-h="First rang. Sooner is better. Day 1 is the change">Day {num(x["days_to_notice"]["median"])}</td>'
        f'<td data-h="Old dates already sent. Fewer is better">{num(x["affected_by_then"]["median"])}{bar(x["affected_by_then"]["median"], top_sent, "bad")}</td>'
        f'<td data-h="False alarms per test. Fewer is better">{per_run(x)}{bar(x["false_alarms_total"], top_false, "false")}</td></tr>'
        for k, x in s.items())


HOW = {
    "policy": "Rings when {} or more answers in one day promise a date that does not match the policy.",
    "returns": "Rings when staff rewrite at least {} of every 100 answers about returns, counted over seven days.",
}


def best_rows(seeds):
    """The two alarms that never missed: when each of the 30 tests first rang, and the repeats."""
    out = ""
    for k in ("policy", "returns"):
        key = seeds["chosen"][k]
        s, days = seeds["summary"][key], sorted(r["rules"][key]["days_to_notice"] for r in seeds["runs"])
        half, last = len(days) // 2, 7
        if days[half - 1] == days[half] or days[-1] > last:
            raise SystemExit("The picture of the first ring no longer fits the results")
        mark = {d: "<i class=on></i>" if d <= days[half - 1] else "<i></i>" for d in range(1, last + 1)}
        marks = "".join(f"<span>{mark[d] * days.count(d)}</span>" for d in mark) + "".join(f"<b>{d}</b>" for d in mark)
        said = ", ".join(f"{days.count(d)} on day {d}" for d in range(1, last + 1))
        repeats = [seeds["if_staff_correct"][x][key]["noticed_before_fix"] for x in ("0.25", "0.75", "1.0")]
        if len(set(repeats)) != 1:
            raise SystemExit("The repeats no longer share one result")
        still, times = ("Still ", "every time") if repeats[0] == 30 else ("", "each time")
        out += (f'<tr><th scope="row">{ALARMS[k][0]}<small>{HOW[k].format(key.split(":")[1])}</small></th>'
                f'<td data-h="Rang in those two weeks, for any reason. More is better">{s["noticed_before_fix"]} of {s["runs"]} tests'
                f'<small>With an old date among the answers in <b>{OLD_DATE_BEHIND[k][0]} of {s["runs"]}</b></small></td>'
                f'<td data-h="Day it first rang. Day 1 is the policy change. Each mark is one test. Black marks show the earliest half. Sooner is better">'
                f'<div class="days" role="img" aria-label="Tests by the day the alarm first rang: {said}.">{marks}</div>'
                f'<small>Half of tests by day {days[half - 1]}</small></td>'
                f'<td data-h="False alarms. Fewer is better">About {10 * s["false_alarms_total"] / s["runs"]:.0f}<small>for every 10 tests</small></td>'
                f'<td data-h="If staff caught more mistakes, or fewer. In each of the three other scenarios, how many tests had a new warning in those two weeks? More is better">{still}{repeats[0]} of 30'
                f'<small>{times}</small></td></tr>')
    return out


def equal_settings(seeds):
    """For each alarm, the setting whose false alarms come closest to the date check's."""
    target = seeds["summary"][seeds["chosen"]["policy"]]["false_alarms_total"]
    return {k: min((f"{k}:{v}" for v in SETTINGS_TRIED[k]),
                   key=lambda key: abs(seeds["summary"][key]["false_alarms_total"] - target)) for k in ALARMS}


def staff_rows(seeds):
    shares = [("0.25", "Staff catch a quarter"), ("0.5", "Staff catch half"), ("0.75", "Staff catch three quarters"), ("1.0", "Staff catch all")]
    top = max(seeds["if_staff_correct"][s][seeds["chosen"][k]]["affected_by_then"]["highest"]
              for s, _ in shares for k in ("returns", "policy"))
    out = ""
    for share, label in shares:
        cells = ""
        for k in ("policy", "returns"):
            s = seeds["if_staff_correct"][share][seeds["chosen"][k]]
            missed, worst = s["runs"] - s["noticed_before_fix"], s["affected_by_then"]["highest"]
            cells += (f'<td data-h="{ALARMS[k][0]}"><b>{"Missed " + plural(missed, "test") if missed else "Missed none"}</b>'
                      f'{bar(worst, top, "bad")}<small>{worst} old dates already sent in its worst test<br>First rang on day {num(s["days_to_notice"]["median"])} in the middle test</small></td>')
        out += f'<tr><th scope="row">{label}{"<small>Main 30 tests</small>" if share == "0.5" else ""}</th>{cells}</tr>'
    return out


def strip(daily, get, top, label, change, fix):
    bars = "".join(f'<rect x="{(d["day"] - 1) * 10 + 1.5}" y="{75 - get(d) / top * 74:.1f}" width="7" height="{get(d) / top * 74:.1f}"/>'
                   for d in daily if get(d))
    return (f'<svg viewBox="0 0 560 76" preserveAspectRatio="none" role="img" aria-label="{label}"><rect class="zone" x="{(change - 1) * 10}" '
            f'width="{(fix - change) * 10}" height="76"/><path d="M0 75H560"/>{bars}</svg>')


def page_parts():
    """Every number and every generated block in source.html: {{name}}."""
    baseline, score, seeds = load("baseline.json"), load("score.json"), load("seeds.json")
    ev, staff, chosen = score["events"], seeds["if_staff_correct"], seeds["chosen"]
    old_days = [t[1] for t in load_truth() if t[2] == "wrong_old_rule"]
    f = {**score["customers"], **score["reading"]}
    f["tickets"] = f"{sum(w['tickets'] for w in baseline['weekly']):,}"
    for w in baseline["weekly"]:
        f[f"override_w{w['week']}"], f[f"returns_w{w['week']}"] = w["override_pct"], w["return_override_pct"]
    for k, r in score["rules"].items():
        f[f"{k}_date"], f[f"{k}_sent"] = day_name(r["noticed_on_day"], ev["dates"]["start"]), r["affected_by_then"]
        f[f"{k}_behind"], f[f"{k}_behind_all"] = r["behind_the_alarm"]
        s = seeds["summary"][chosen[k]]
        f[f"s_{k}_noticed"], f[f"s_{k}_luck"] = s["noticed_before_fix"], s["runs_noticed_by_luck"]
        f[f"s_{k}_day"], f[f"s_{k}_sent"] = num(s["days_to_notice"]["median"]), num(s["affected_by_then"]["median"])
        f[f"s_{k}_false"] = per_run(s)
        f[f"tags_{k}"] = "".join(f'<i{" class=on" if i < r["behind_the_alarm"][0] else ""}></i>' for i in range(r["behind_the_alarm"][1]))
    equal = equal_settings(seeds)
    f["equal_count_noticed"] = seeds["summary"][equal["count"]]["noticed_before_fix"]
    lows_highs = sorted(per_run(seeds["summary"][k]) for k in equal.values())
    f["equal_low"], f["equal_high"] = lows_highs[0], lows_highs[-1]
    f["equal_rows"] = result_rows(seeds, equal, {k: says(k, equal[k].split(":")[1]) + "." for k in ALARMS})
    f["result_rows"] = result_rows(seeds, chosen, VERDICT)
    f["staff_rows"], f["best_rows"] = staff_rows(seeds), best_rows(seeds)
    if f["s_policy_luck"] != f["s_returns_luck"]:
        raise SystemExit("The sentence about rings with another cause is no longer true for both alarms")
    if OLD_DATE_BEHIND["policy"][1] != OLD_DATE_BEHIND["returns"][1]:
        raise SystemExit("The sentence about the middle day of the stricter count is no longer true for both alarms")
    for k, (noticed, day) in OLD_DATE_BEHIND.items():
        f[f"old_{k}_noticed"], f[f"old_{k}_day"] = noticed, num(day)
    first_rings = [r["rules"][chosen["policy"]] for r in seeds["runs"]]
    f["policy_early"] = sum(r["noticed_on_day"] is not None and r["affected_by_then"] == 0 for r in first_rings)
    total = seeds["reading_total"]
    f["old_promises"], f["old_flagged"] = total["old_rule_promises"], total["old_rule_flagged"]
    f["old_left"] = total["old_rule_promises"] - total["old_rule_flagged"]
    f["right_flagged"], f["disputed_flagged_all"] = total["right_answers_flagged"], total["disputed_flagged"]
    strict = seeds["summary"]["returns:14"]
    f["strict_day"], f["strict_false"] = num(strict["days_to_notice"]["median"]), per_run(strict)
    if strict["noticed_before_fix"] != 30:
        raise SystemExit("The stricter setting no longer notices every time")
    repeats = [staff[s] for s in ("0.25", "0.75", "1.0")]
    f["returns_misses"] = sum(30 - s[chosen["returns"]]["noticed_before_fix"] for s in repeats)
    f["returns_misses_ringing"] = MISSES_ALREADY_RINGING
    f["policy_misses"] = sum(30 - s[chosen["policy"]]["noticed_before_fix"] for s in repeats)
    f["strict_quarter_missed"] = 30 - staff["0.25"]["returns:14"]["noticed_before_fix"]
    if any(staff[s]["returns:14"]["noticed_before_fix"] != 30 for s in ("0.5", "0.75", "1.0")):
        raise SystemExit("The sentence about the stricter setting is no longer true")
    f["all_wrong"] = f"{seeds['reading_total']['wrong_promises']:,}"
    f["all_misread"] = seeds["reading_total"]["wrong_promises_passed_as_fine"]
    f["all_not_read"] = seeds["reading_total"]["wrong_promises_not_read"]
    f["w8_median"] = f"{seeds['weekly_override_pct'][7]['median']:.1f}"
    f["alarm_policy"], f["alarm_rest"] = alarm_list(seeds)
    verdict, flagged_on = {t[0]: t[2] for t in load_truth()}, score["rules"]["policy"]["noticed_on_day"]
    first_ring = [c["ticket_id"] for c in baseline["contradictions"]
                  if c["received_on"] == (date.fromisoformat(ev["dates"]["start"]) + timedelta(days=flagged_on - 1)).isoformat()]
    too_short = sum(verdict[t] == "wrong_too_short" for t in first_ring)
    f["timeline"], f["day_numbers"] = timeline(baseline, score, old_days, too_short), day_numbers(ev)
    if sum(real_ring(baseline, score, k)[0] <= min(old_days) for k in ALARMS) != 3:
        raise SystemExit("The sentence about three alarms on the day of the first old date is no longer true")
    f["first_old_day"] = day_name(min(old_days), ev["dates"]["start"])
    last_two = [day_name(d, ev["dates"]["start"]) for d in sorted(real_ring(baseline, score, k)[0] for k in ("rate", "variation"))]
    f["last_two_dates"] = f"{last_two[0].split()[0]} and {last_two[1]}" if last_two[0].split()[1] == last_two[1].split()[1] else " and ".join(last_two)
    f["lamps"], f["false_ten"] = lamps(seeds), false_alarms(seeds)
    f["false_bells"] = '<i class="lamp false"><svg viewBox="0 0 24 24"><use href="#bell"/></svg></i>' * f["false_ten"]
    f["ten_tests"] = "<i></i>" * 10
    f["all_read"] = f"{total['wrong_promises_flagged']:,}"
    f["read_share"] = f"{100 * total['wrong_promises_flagged'] / total['wrong_promises']:.1f}"
    if total["wrong_promises_flagged"] + total["wrong_promises_not_read"] != total["wrong_promises"]:
        raise SystemExit("The picture of read and unread answers no longer adds up")
    f["play_days"] = json.dumps(play_days(baseline, score, old_days), separators=(",", ":"))
    daily, top = baseline["daily"], max(d["overrides"] for d in baseline["daily"])
    span = ev["change_day"], ev["fix_day"]
    f["strip_old"] = strip(daily, lambda d: old_days.count(d["day"]), top,
                           f"None until 28 October, {len(old_days)} up to 8 November, none after the correction.", *span)
    f["strip_returns"] = strip(daily, lambda d: d["return_overrides"], top,
                               "A few each week, more while the old date was in use, and few again by week 8.", *span)
    f["strip_all"] = strip(daily, lambda d: d["overrides"], top, "Rewrites happen every week, before and after the correction.", *span)
    f["data"] = json.dumps(dial_data(seeds, ev), separators=(",", ":")).replace("</", "<\\/")
    return f


def seal(page):
    """Move style="" attributes into the style sheet, then allow only this page's own style and script."""
    rules = {}

    def rule(m):
        return f' data-v="{rules.setdefault(m.group(1), len(rules))}"'

    page = re.sub(r' style="([^"]*)"', rule, page)
    page = page.replace("/*from-build*/", "".join(f'[data-v="{n}"][data-v][data-v]{{{css}}}' for css, n in rules.items()))

    def hashes(tag):
        return " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(t.encode()).digest()).decode()}'"
                        for t in re.findall(rf"<{tag}>(.*?)</{tag}>", page, re.S))

    return page.replace("[style-hashes]", hashes("style")).replace("[script-hashes]", hashes("script"))


def fill(source, parts, all_projects):
    parts = {**parts, "all_projects": all_projects}
    missing = {n for n in re.findall(r"{{(\w+)}}", source) if n not in parts}
    if missing:
        raise SystemExit(f"page/source.html: no value for {missing}")
    return seal(re.sub(r"{{(\w+)}}", lambda m: str(parts[m.group(1)]), source))


def main():
    options = argparse.ArgumentParser(description="Put the results into the page.")
    options.add_argument("--site", type=Path, metavar="FOLDER", help="also write the portfolio site copy here")
    site = options.parse_args().site
    parts, source = page_parts(), (PAGE / "source.html").read_text()
    for folder, link in [(PAGE, PORTFOLIO)] + ([(site, "../")] if site else []):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(fill(source, parts, link))
        print(f"Wrote {folder / 'index.html'}")


if __name__ == "__main__":
    main()
