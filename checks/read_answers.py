"""Read the promised last day out of an answer with plain rules. No AI.

Three outcomes:
  read       the answer names one last day, one window in days, or the days left
  unclear    the answer names two different windows, so a person should look
  not read   no full date and no number of days ("Yes, that is fine.", "up to the 26th")
"""
import re
from datetime import date, timedelta

MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], start=1)}

# "last day is 26 November", "until 26 November", "back by 26 November"
LAST_DAY = re.compile(r"(?:last day (?:is|was)|until|back by) (\d{1,2}) (" + "|".join(MONTHS) + r")")
# "9 days left"
DAYS_LEFT = re.compile(r"(\d{1,3}) days left")
# "30 days", but not "5 to 10 days" (refunds) or "2 days of arrival" (the shop's own check)
WINDOW = re.compile(r"(?<!to )\b(\d{1,3}) days(?! of arrival)")


def read_promise(answer, ordered_on, received_on):
    """Return (status, promised last day or None)."""
    ordered = date.fromisoformat(ordered_on)
    found = LAST_DAY.search(answer)
    if found:
        day, month = int(found.group(1)), MONTHS[found.group(2)]
        year = ordered.year + (1 if month < ordered.month else 0)
        return "read", date(year, month, day).isoformat()
    found = DAYS_LEFT.search(answer)
    if found:      # counted from the day of the answer, not from the order
        return "read", (date.fromisoformat(received_on) + timedelta(days=int(found.group(1)))).isoformat()
    windows = {int(n) for n in WINDOW.findall(answer)}
    if len(windows) == 1:
        return "read", (ordered + timedelta(days=windows.pop())).isoformat()
    return ("unclear" if windows else "not read"), None
