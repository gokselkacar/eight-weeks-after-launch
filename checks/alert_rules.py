"""Five alert rules. Each looks at one day and answers: raise the alarm, yes or no?

A day only holds what was known by that evening. Days 1 to 14 are the settling-in
period: no rule may fire, and rule 3 learns what normal looks like.
"""
import math

QUIET_DAYS = 14

RULES = {
    "count":     {"name": "Fixed number", "setting": 6,
                  "says": "Staff rewrite {} answers in one day"},
    "rate":      {"name": "Fixed share", "setting": 10,
                  "says": "Staff rewrite {}% of answers over seven days"},
    "variation": {"name": "Normal variation", "setting": 3,
                  "says": "The seven-day share of rewrites is {} standard errors above the first two weeks"},
    "returns":   {"name": "Return rewrites", "setting": 12,
                  "says": "Staff rewrite {}% of return answers over seven days"},
    "policy":    {"name": "Policy check", "setting": 3,
                  "says": "{} answers in one day contradict the policy for that order"},
}

# Every setting tried, so nobody has to trust the five chosen above.
SETTINGS_TRIED = {
    "count": [4, 5, 6, 7, 8, 9, 10],
    "rate": [8, 9, 10, 11, 12, 13, 14],
    "variation": [1, 1.5, 2, 2.5, 3, 3.5, 4],
    "returns": [8, 10, 12, 14, 16, 18, 20],
    "policy": [1, 2, 3, 4, 5, 6],
}


def normal_share(daily):
    first = [d for d in daily if d["day"] <= QUIET_DAYS]
    return sum(d["overrides"] for d in first) / sum(d["answered"] for d in first)


def fires(rule, setting, day, normal):
    if rule == "count":
        return day["overrides"] >= setting
    if rule == "policy":
        return day["contradictions"] >= setting
    if rule == "returns":
        return day["return_overrides_7"] / day["return_answered_7"] >= setting / 100
    share = day["overrides_7"] / day["answered_7"]
    if rule == "rate":
        return share >= setting / 100
    if rule == "variation":
        standard_error = math.sqrt(normal * (1 - normal) / day["answered_7"])
        return share > normal + setting * standard_error
    raise ValueError(rule)


def alarms(rule, setting, daily):
    """Alarm periods as [first day, last day]. Days in a row count as one alarm."""
    normal = normal_share(daily)
    periods = []
    for day in daily:
        if day["day"] <= QUIET_DAYS or not fires(rule, setting, day, normal):
            continue
        if periods and periods[-1][1] == day["day"] - 1:
            periods[-1][1] = day["day"]
        else:
            periods.append([day["day"], day["day"]])
    return periods
