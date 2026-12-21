-- Q: Which customers are actively adopting the product, and does it show in their risk?
SELECT
    CASE
        WHEN sessions_last_30_days = 0 THEN 'No sessions'
        WHEN sessions_last_30_days <= 5 THEN '1-5 sessions'
        WHEN sessions_last_30_days <= 15 THEN '6-15 sessions'
        ELSE '16+ sessions'
    END                                                         AS sessions_last_30_days,
    COUNT(*)                                                    AS accounts,
    ROUND(AVG(health_score), 1)                                 AS avg_health,
    ROUND(AVG(churn_risk_score), 1)                             AS avg_risk_score
FROM staging.churn_risk
GROUP BY 1
ORDER BY MIN(sessions_last_30_days);
