-- Compare every promise with the policy that covers that order.
-- The order date picks the policy version, not the day the customer wrote.
CREATE TEMP VIEW compared AS
SELECT
  t.ticket_id,
  t.received_on,
  t.channel,
  t.ordered_on,
  p.policy_id,
  p.window_days,
  date(t.ordered_on, '+' || p.window_days || ' days') AS allowed_last_day,
  r.promised_last_day,
  CASE
    WHEN r.status <> 'read' THEN r.status
    WHEN r.promised_last_day = date(t.ordered_on, '+' || p.window_days || ' days') THEN 'matches'
    WHEN r.promised_last_day > date(t.ordered_on, '+' || p.window_days || ' days') THEN 'too long'
    ELSE 'too short'
  END AS result
FROM promises r
JOIN tickets t USING (ticket_id)
JOIN policy_versions p
  ON  p.topic = t.topic
  AND t.ordered_on >= p.orders_from
  AND (p.orders_to IS NULL OR t.ordered_on <= p.orders_to);
