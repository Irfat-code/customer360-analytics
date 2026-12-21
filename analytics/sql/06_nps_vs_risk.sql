-- Q: How does customer satisfaction (NPS) relate to retention risk?
SELECT
    CASE
        WHEN avg_nps_score IS NULL THEN 'No NPS response'
        WHEN avg_nps_score >= 9 THEN 'Promoter (9-10)'
        WHEN avg_nps_score >= 7 THEN 'Passive (7-8)'
        ELSE 'Detractor (0-6)'
    END                                                         AS nps_group,
    COUNT(*)                                                    AS accounts,
    ROUND(AVG(health_score), 1)                                 AS avg_health,
    ROUND(AVG(churn_risk_score), 1)                             AS avg_risk_score,
    ROUND(100.0 * AVG(CASE WHEN churn_risk_category IN ('Critical', 'High') THEN 1 ELSE 0 END), 1)
                                                                AS pct_critical_or_high
FROM staging.churn_risk
GROUP BY 1
ORDER BY MIN(COALESCE(avg_nps_score, -1)) DESC;
