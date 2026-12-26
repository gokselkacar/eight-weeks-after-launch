-- Where do the contradictions come from? Channel and policy version, all eight weeks.
SELECT policy_id, channel,
       COUNT(*)                   AS promises,
       SUM(result = 'too long')   AS too_long,
       SUM(result = 'too short')  AS too_short
FROM compared
GROUP BY policy_id, channel
ORDER BY policy_id, channel;
