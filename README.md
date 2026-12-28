# Eight weeks after launch

Testing alarms for a support assistant.

![A return label. The support assistant said 27 November. The shop's new policy said 11 November.](page/share.png)

A fictional shop cuts the time for returns from 30 days to 14 for new orders. For two weeks, its support assistant keeps giving some customers the old date. I played out the shop's first eight weeks 30 times with different customers to test five ways of warning staff.

The shop, the customers, the staff and the policies are fictional. The support assistant is a script that picks sentences from a list. No AI model was tested.

**My part.** I chose the design and asked for more pictures and less text. I approved the page before it went online. I direct the AI agents that wrote the script and the answer key, ran the tests and counted the results.

## What I found

One alarm checked return dates against the shop's policy. In all 30 tests, at least one answer that set it off gave the old date. The other four alarms counted how often staff sent customers a corrected answer, which I call a rewrite. For the alarm that counted only rewrites of return answers, an old date appeared among the answers that set it off in 25 of 30 tests. The alarms that counted rewrites across all topics were slower or gave more false alarms.

| Alarm | Tests with a new warning in the two weeks, for any reason | First warning, median day | Old dates already sent, median count | Average false alarms per test |
|---|---|---|---|---|
| Check the dates | 30 of 30 | Day 2.5 | 4 | 0.7 |
| Rewrites of return answers | 30 of 30 | Day 3.5 | 5 | 0.7 |
| Rewrites per 100 answers | 29 of 30 | Day 5 | 8 | 0.8 |
| More rewrites than usual | 25 of 30 | Day 8 | 14.5 | 0.4 |
| Rewrites in one day | 29 of 30 | Day 3 | 3 | 2.6 |

Day 1 is the day the policy changed. The table counts any new warning during the two weeks the saved reply was wrong. An alarm already ringing when the policy changed counts as a miss unless it starts again during those two weeks. A warning that starts outside those weeks is a false alarm. One test can have several.

The median is the middle value after sorting the results, or the average of the two middle values. I left missed tests out of the first warning column. I counted every answer with the old date sent by the evening of the first warning, including answers staff corrected later. For a miss, I counted all the old dates sent during the two weeks.

- **An alarm could ring for another reason.** For the date check, the answers that set off the first warning included no old date in 6 of 30 tests. The same was true in 6 of 30 tests for rewrites of return answers. The table counts those warnings too, so it can't tell us whether an alarm found the problem.
- **When did a warning first involve an old date?** I counted the first warning where at least one answer that set off the alarm gave the old date. That could be a later warning. The date check had one in all 30 tests and the alarm for rewrites of return answers had one in 25. Among the tests that qualified for each alarm, the median was day 4 for both. The alarm might still have rung without that answer.
- **What if staff caught more or fewer mistakes?** In each of three other scenarios, the date check gave a new warning during the two weeks in 30 of 30 tests. The alarm for rewrites of return answers did so in 28 of 30. These counts include warnings for any reason. The mix of customers also differed between scenarios.

[The results in detail](results/README.md) has the settings, the ranges and the other scenarios.

## Run it yourself

You need Python 3.9 or newer. Once you have Python, there's nothing else to install. Everything runs offline. Run the commands from this folder.

```sh
python3 data/generate.py
python3 answers/make_key.py
python3 checks/run_baseline.py
python3 scoring/score.py
python3 scoring/run_seeds.py
python3 page/build.py
python3 -m unittest discover -s tests
```

The first three commands create the data, the answer key and the results of the checks. The next two measure how well the alarms did. `run_seeds.py` repeats the test 30 times and takes about a minute. The last two commands build the page and check that the code works.

You should get the same files that are already here. Only `shop.db` may differ in how it stores the data. A test checks that every row is the same. Open `page/index.html` in a browser. It needs no server.

- `data/` has the code that simulates the shop and the data from one saved test. [About the data](data/README.md) explains what happens in the eight weeks.
- `checks/` has the code that reads dates and the five alarms. It uses SQL, a language for working with data in tables, to compare dates and count answers. The numbered SQL files work only through `run_baseline.py`, which creates the tables they need without saving them.
- `answers/` has the answer key. The checks never read it, and a test proves it. [About the key](answers/README.md) lists the 25 cases where people could disagree.
- `scoring/` measures how well the alarms did in the first test and repeats the test 30 times.
- `page/` has the page. Edit `source.html`, never `index.html`.

## What it does not prove

- The script sets how often the assistant gives a wrong date and how often staff notice. The results don't tell us how often either happens in a real shop or which alarm would suit one.
- The date check was written for exactly this mistake. That gives the date check an advantage here. It would miss a rude answer or a wrong fact about a product.
- The date check was made for the sentences the script uses. Even so, it couldn't read 148 of the 1,367 wrong promises. It left those for a person to review. Real customers and assistants use a wider range of phrases, which could lead to more mistakes.
- The date check works only if someone updates the policy list on the day the policy changes.

## Live page

[gokselkacar.github.io/how-i-work/eight-weeks-after-launch](https://gokselkacar.github.io/how-i-work/eight-weeks-after-launch/)
