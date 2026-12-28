# The results in detail

I tested five alarms at a fictional shop where chat replies kept promising 30 days for returns after the limit fell to 14 days for new orders. In the main 30 tests, the date check and the alarm for rewrites of return answers both sounded during the problem in all 30 tests. The date check sounded sooner in the middle test. Sometimes another mistake triggered the first warning.

The scripts write the three JSON files the page reads. `baseline.json` and `score.json` hold the first reported test, identified by seed 101. `seeds.json` holds all 30 tests, the other scenarios and all 34 settings I tried.

An **old date** is a wrong return deadline that gives a new order 30 days instead of 14. A **rewrite** is a follow-up answer from staff. The customer always gets the original answer first. Staff review some answers and send rewrites the same day or up to two days later. Some fix a wrong date. Many change the tone or add a missing detail.

## The five alarms over 30 tests

| Alarm | Name in the files | Noticed | Middle day (range) | Old dates already sent, middle test (range) | False alarms per test |
|---|---|---|---|---|---|
| **Check the dates.** 3 answers in a day promise a date that does not match the policy | Policy check | 30 of 30 | 2.5 (1 to 7) | 4 (0 to 10) | 0.7 |
| **Rewrites of return answers.** 12 of every 100 over seven days | Return rewrites | 30 of 30 | 3.5 (1 to 7) | 5 (0 to 12) | 0.7 |
| **Rewrites per 100 answers.** 10 of every 100 on any topic over seven days | Fixed share | 29 of 30 | 5 (1 to 11) | 8 (0 to 36) | 0.8 |
| **More rewrites than usual.** 3 standard errors above weeks 1 and 2 | Normal variation | 25 of 30 | 8 (1 to 13) | 14.5 (1 to 42) | 0.4 |
| **Rewrites in one day.** 6 on any topic | Fixed number | 29 of 30 | 3 (1 to 13) | 3 (0 to 28) | 2.6 |

I calculate the middle day (the median) using only tests in which the alarm sounded during the problem. For the old dates column, I include missed tests and count every old date sent in those tests. I also count answers that staff corrected later. I leave out other mistakes, such as giving an older order 14 days.

## If staff catch more or fewer mistakes

In the main 30 tests, staff rewrite about half the wrong dates. I tried three other scenarios, with 30 tests each, to see how the two best alarms performed when staff caught more or fewer mistakes. Changing how often staff intervene also changes the script's later random choices. Each scenario therefore has a different mix of customers.

| Wrong dates staff catch | Check the dates: missed tests, worst test | Rewrites of return answers: missed tests, worst test |
|---|---|---|
| A quarter | 0 missed, 10 old dates | 2 missed, 28 old dates |
| Half, the main 30 tests | 0 missed, 10 old dates | 0 missed, 12 old dates |
| Three quarters | 0 missed, 19 old dates | 2 missed, 42 old dates |
| All | 0 missed, 9 old dates | 2 missed, 39 old dates |

The alarm for rewrites of return answers missed six tests across the scenarios. In five of those tests it was already ringing when the policy changed, so nobody got a new warning. I also tried raising the threshold to 14 rewrites per 100 return answers over seven days. That setting missed two tests when staff caught a quarter of the wrong dates and none in the other scenarios. In the main 30 tests, its middle day was day 4, with 0.3 false alarms per test.

When staff caught a quarter or half of the wrong dates, the date check's middle day was at least a day earlier than the rewrite alarm's. When staff caught three quarters, the middle day was day 3 for both. When staff caught every wrong date, the rewrite alarm was half a day earlier.

## Is the test fair?

- **Settings.** The settings for four alarms were chosen using seeds 1 to 10 before I ran the 30 reported tests. A review then pointed out that I had left out the strongest rival to the date check, the alarm for rewrites of return answers. I used seeds 1 to 10 to choose its setting too, but I had already seen the other alarms' results.
- **Luck.** An alarm can ring in the right week for the wrong reason. The main count includes warnings even if no old date helped trigger them. That happened on the first warning in 6 of 30 tests for the date check, 6 of 30 for rewrites of return answers and 10 of 29 for rewrites in one day. In four of those six date check tests (seeds 116, 120, 123 and 128), the first warning came before anyone received an old date.

  I also counted tests in which an old date helped trigger a warning, even if it came later. The date check did this in all 30 tests and the alarm for rewrites of return answers in 25. For both alarms, the middle test had such a warning by day 4.
- **Individual answers.** Across 30 tests, the date check accepted none of the 1,367 wrong promises as correct. It could not interpret 148 of them. Of the 959 answers that gave an old date, it flagged 821 and left 138 for a person to review. It also flagged 270 correct answers and 299 disputed ones.

`python3 scoring/run_seeds.py --dev` repeats the ten tests used to choose the settings. It writes nothing.
