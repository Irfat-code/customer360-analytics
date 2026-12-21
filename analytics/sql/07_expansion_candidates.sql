-- Q: Which accounts are good candidates for expansion or referrals?
SELECT
    tier,
    COUNT(*) FILTER (WHERE health_score >= 80 AND sessions_last_30_days > 5)          AS expansion_candidates,
    ROUND(SUM(total_arr) FILTER (WHERE health_score >= 80 AND sessions_last_30_days > 5)) AS their_arr,
    COUNT(*) FILTER (WHERE avg_nps_score >= 9 AND health_score >= 70)                 AS referral_candidates,
    COUNT(*) FILTER (WHERE health_score >= 80)                                        AS accounts_health_80_plus,
    MAX(health_score)                                                                 AS max_health
FROM staging.recommended_actions
GROUP BY tier
ORDER BY expansion_candidates DESC;
