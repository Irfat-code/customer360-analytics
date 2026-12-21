-- Q: Why are accounts at risk? Critical and High accounts grouped by the signal behind their action.
SELECT
    recommended_action,
    COUNT(*)                                                    AS accounts,
    ROUND(SUM(total_arr))                                       AS arr,
    ROUND(AVG(churn_risk_score), 1)                             AS avg_risk_score
FROM staging.recommended_actions
WHERE churn_risk_category IN ('Critical', 'High')
GROUP BY recommended_action
ORDER BY accounts DESC;
