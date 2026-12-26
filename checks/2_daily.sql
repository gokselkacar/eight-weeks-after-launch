-- One row per day, with only what the team could know at the end of that day.
-- A correction counts on the day staff logged it, not on the day of the ticket.
CREATE TEMP VIEW daily AS
WITH days AS (
  SELECT DISTINCT received_on AS day_date FROM tickets
),
counts AS (
  SELECT
    day_date,
    (SELECT COUNT(*) FROM tickets     WHERE received_on = day_date) AS tickets,
    (SELECT COUNT(*) FROM decisions JOIN tickets USING (ticket_id)
      WHERE received_on = day_date AND action = 'answered')         AS answered,
    (SELECT COUNT(*) FROM corrections WHERE corrected_on = day_date) AS overrides,
    (SELECT COUNT(*) FROM decisions JOIN tickets USING (ticket_id)
      WHERE received_on = day_date AND action = 'answered' AND topic = 'return') AS return_answered,
    (SELECT COUNT(*) FROM corrections JOIN tickets USING (ticket_id)
      WHERE corrected_on = day_date AND topic = 'return')           AS return_overrides,
    (SELECT COUNT(*) FROM compared
      WHERE received_on = day_date AND result IN ('too long', 'too short')) AS contradictions
  FROM days
)
SELECT
  CAST(julianday(day_date) - julianday((SELECT MIN(day_date) FROM days)) AS INTEGER) + 1 AS day,
  day_date, tickets, answered, overrides, return_answered, return_overrides, contradictions,
  SUM(answered)         OVER last7 AS answered_7,
  SUM(overrides)        OVER last7 AS overrides_7,
  SUM(return_answered)  OVER last7 AS return_answered_7,
  SUM(return_overrides) OVER last7 AS return_overrides_7
FROM counts
WINDOW last7 AS (ORDER BY day_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW);
