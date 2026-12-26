-- Contradicting answers that no one on staff has corrected. These customers may need a message.
SELECT x.ticket_id, x.received_on, x.channel, x.ordered_on, x.promised_last_day, x.allowed_last_day, x.result
FROM compared x
LEFT JOIN corrections c USING (ticket_id)
WHERE x.result IN ('too long', 'too short') AND c.ticket_id IS NULL
ORDER BY x.received_on, x.ticket_id;
