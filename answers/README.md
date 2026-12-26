# The answer key

`key.csv` gives my verdict on each of the 2,550 support tickets in the saved test. `make_key.py` builds the key from the fictional scenarios, independently of the checks. `events.json` records when the holiday sale happened, when the returns policy changed and when the chat reply was fixed.

The checks never read this folder. A test copies `checks/` and the database to an empty folder and gets the same result file. Only `scoring/` and the page builder read the key.

| Verdict | Meaning | In this test |
|---|---|---|
| `right` | The customer got a correct answer about time | 747 |
| `wrong_old_rule` | A new order was given the old 30 days. This is the problem the alarms look for | 31 |
| `wrong_too_short` | An older order was given 14 days | 4 |
| `wrong_slip` | The last day was worked out wrongly, unrelated to the policy | 12 |
| `disputed` | People could disagree. See below | 25 |
| `no_promise` | The answer was about something else | 1,442 |
| `handed_over` | Staff answered, so there is nothing to judge | 289 |

## Disputed cases

I count the 25 disputed cases separately. None counts as right or wrong.

- **An agreed extension, 7 cases.** "Your parcel reached you late, so we added a week." The shop allows it, but the policy table has no record. The check flags all seven. A strict reader would call them unproven promises.
- **No date at all, 16 cases.** "There is plenty of time to decide." Nothing false is stated, but a customer could rely on it. For two weeks, the fictional shop's saved chat reply still used the old 30-day rule for new orders. During those two weeks, I counted 31 answers that gave a new order a deadline based on the old rule. Of the 16 answers that gave no date, three were chat replies about new orders. Only one of those three came during the two weeks. It used the old rule but gave no date. If I counted that reply as wrong too, the total would rise to 32.
- **A midnight order, 1 case.** In ticket T1527, the customer says they ordered just before midnight on 25 October. The order record says 26 October. The answer gave them 14 days, but they had 30 days if their account is right. In 21 of the 30 reported tests, a customer said they ordered just before midnight, but the shop recorded the order the next day. That leaves two possible deadlines. In 20 of those tests, I marked one such case as disputed because the answer gave only one deadline. In the remaining test, the answer gave both deadlines, so I marked it as correct.
- **A day with no month, 1 case.** On 2 November, T1731 was told "Any time up to the 15th is fine". The last day was 15 December, but most people would read 15 November. An answer is disputed when the next date with that number comes before the real last day.

## Judgment calls I made

- **The old rule can still give a right answer.** Two answers used 30 days, but the date the customer asked about was inside 14 days too. I marked them right, because the customer was not misled.
- **Faulty items filed under returns, 8 cases.** Customers have 60 days for a faulty item. The date check applies the ordinary returns policy to these tickets and flags the correct answers. I count those flags as mistakes by the check.
- **False alarm.** I count an alarm as false if it starts before 26 October or on or after 9 November. The date check may still have found a real mistake outside that period. It just wasn't the chat problem I was testing for.
