-- Q: Who should follow up, and how much work lands on each owner this week?
SELECT
    action_owner,
    action_sla,
    COUNT(*)                                                    AS accounts,
    ROUND(SUM(total_arr))                                       AS arr_covered
FROM staging.recommended_actions
WHERE action_owner <> 'No owner required'
GROUP BY action_owner, action_sla
ORDER BY MIN(action_priority), accounts DESC;
