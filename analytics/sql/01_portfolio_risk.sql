-- Q: How much of the customer base, and of recurring revenue, sits in each risk category?
SELECT
    churn_risk_category,
    COUNT(*)                                                    AS accounts,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)          AS pct_accounts,
    ROUND(SUM(total_arr))                                       AS arr,
    ROUND(100.0 * SUM(total_arr) / SUM(SUM(total_arr)) OVER (), 1) AS pct_arr,
    ROUND(AVG(health_score), 1)                                 AS avg_health
FROM staging.churn_risk
GROUP BY churn_risk_category
ORDER BY CASE churn_risk_category WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END;
