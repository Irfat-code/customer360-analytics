-- Q: Are unresolved support issues affecting customer health?
SELECT
    CASE
        WHEN critical_tickets = 0 THEN '0 critical tickets'
        WHEN critical_tickets <= 2 THEN '1-2'
        WHEN critical_tickets <= 4 THEN '3-4'
        ELSE '5+'
    END                                                         AS critical_ticket_band,
    COUNT(*)                                                    AS accounts,
    ROUND(AVG(health_score), 1)                                 AS avg_health,
    ROUND(AVG(churn_risk_score), 1)                             AS avg_risk_score,
    ROUND(100.0 * AVG(CASE WHEN churn_risk_category IN ('Critical', 'High') THEN 1 ELSE 0 END), 1)
                                                                AS pct_critical_or_high
FROM staging.churn_risk
GROUP BY 1
ORDER BY MIN(critical_tickets);
