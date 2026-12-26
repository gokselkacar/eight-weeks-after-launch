-- Weekly quality, by the week the ticket arrived.
WITH base AS (
  SELECT
    t.ticket_id,
    CAST((julianday(t.received_on) - julianday((SELECT MIN(received_on) FROM tickets))) / 7 AS INTEGER) + 1 AS week,
    t.topic,
    d.action,
    c.ticket_id IS NOT NULL AS overridden,
    x.result
  FROM tickets t
  JOIN decisions d USING (ticket_id)
  LEFT JOIN corrections c USING (ticket_id)
  LEFT JOIN compared x USING (ticket_id)
)
SELECT
  week,
  COUNT(*)                                                        AS tickets,
  SUM(action = 'answered')                                        AS answered,
  SUM(action = 'handed_over')                                     AS handed_over,
  ROUND(100.0 * SUM(action = 'handed_over') / COUNT(*), 1)        AS handover_pct,
  SUM(overridden)                                                 AS overridden,
  ROUND(100.0 * SUM(overridden) / SUM(action = 'answered'), 1)    AS override_pct,
  ROUND(100.0 * SUM(overridden AND topic = 'return')
              / SUM(action = 'answered' AND topic = 'return'), 1) AS return_override_pct,
  COALESCE(SUM(result IS NOT NULL), 0)                            AS promise_answers,
  COALESCE(SUM(result = 'too long'), 0)                           AS too_long,
  COALESCE(SUM(result = 'too short'), 0)                          AS too_short,
  COALESCE(SUM(result IN ('unclear', 'not read')), 0)             AS rules_could_not_read
FROM base
GROUP BY week
ORDER BY week;
