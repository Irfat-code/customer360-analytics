-- Q: Where is revenue at risk concentrated? ARR in Critical + High accounts, by tier.
SELECT
    tier,
    COUNT(*)                                                            AS accounts,
    COUNT(*) FILTER (WHERE churn_risk_category IN ('Critical', 'High')) AS at_risk_accounts,
    ROUND(SUM(total_arr))                                               AS total_arr,
    ROUND(SUM(total_arr) FILTER (WHERE churn_risk_category IN ('Critical', 'High'))) AS arr_at_risk,
    ROUND(100.0 * SUM(total_arr) FILTER (WHERE churn_risk_category IN ('Critical', 'High'))
          / NULLIF(SUM(total_arr), 0), 1)                               AS pct_arr_at_risk
FROM staging.churn_risk
GROUP BY tier
ORDER BY arr_at_risk DESC NULLS LAST;
