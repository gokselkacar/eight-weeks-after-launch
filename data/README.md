# The data

I simulated eight weeks of customer support at Hobbin & Thrale, a fictional shop, from 28 September to 22 November 2026. When the shop shortened its return period, the chat assistant kept quoting the old rule. A script produced the replies. No AI model was involved.

`frozen/` holds one saved test with 2,550 tickets, 2,550 decisions, 199 staff corrections and 3 policy versions. Its seed is 101. A seed is the starting number that lets the script repeat the same random choices. Each table is a CSV file, and `shop.db` holds the same tables in SQLite. `SHA256SUMS` covers the CSV files.

| Table | One row is |
|---|---|
| `tickets` | A customer question, with the channel, the topic picked on the form and the order date |
| `decisions` | What the assistant did: answered (with the text) or handed over to staff |
| `corrections` | A staff rewrite, on the day staff logged it. It can come up to two days after the ticket |
| `policy_versions` | A return window and the order dates it covers |

## What happens in the script

- Week 3, 12 to 18 October: a holiday sale brings about 1.8 times the tickets. Answer quality stays the same. Handovers rise a little.
- From 26 October, customers have 14 days to return orders placed on or after that date. They still have 30 days for earlier orders.
- 26 October to 8 November: 9 in 10 chat answers about new orders still use 30 days. Email uses the new policy, but gives 14 days to 8% of older orders.
- 9 November: the saved chat reply is corrected. The email mistake stays.

The problem starts slowly because few customers have a new order on day one.

## Why plain rules do not solve all of it

- Some answers are only "Yes, that is fine", and the date is in the question.
- Some say "about a month" or "up to the 26th".
- Some answers contain other numbers, such as days until a refund.
- Some faulty items are filed under returns, where a different window applies.
- I set the script so staff fix about half the wrong dates in the main 30 tests. After the policy changes, staff also "correct" a few right ones.

The data does not label these cases for the checks. I chose the rates in `scenario.py` under `SETTINGS`. They do not come from a real shop.

## Which seeds were used for what

I used seeds 1 to 10 to build the script and choose the alarm settings. I report results for seeds 101 to 130. I added the alarm for rewrites of return answers after seeing the reported results for the other four alarms. I still used seeds 1 to 10 to choose its setting. The page shows seed 101 because it was the first reported test.

## Look at it yourself

`python3 data/generate.py --verify` compares the saved data with the generator and writes nothing. If you have the `sqlite3` command, this shows the policy versions and the answer on top of the page:

```sh
sqlite3 -header -column data/frozen/shop.db "SELECT * FROM policy_versions"
sqlite3 -header -column data/frozen/shop.db "SELECT * FROM tickets JOIN decisions USING (ticket_id) WHERE ticket_id = 'T1512'"
```
