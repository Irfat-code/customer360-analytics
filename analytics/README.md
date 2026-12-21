# Analytics

Eight SQL analyses that answer the business questions in the main README, run directly against the dbt marts (`customer_health`, `churn_risk`, `recommended_actions`).

GitHub Actions runs every query on each push, against a freshly built warehouse, so they're always in step with the models. The results below come from the CI run on 21 December 2026.

> **Read these results with the data in mind.** The source data is simulated, and every value is drawn independently at random (see [`datasets/`](../datasets/)). So when risk rises with critical tickets, that's the scoring formula working as written, not evidence about real customers. What the analyses *do* show reliably is how the scoring and action rules sort a portfolio, and where those rules break down. That turned out to be the most useful finding.

## Run them yourself

```bash
docker compose up -d
python scripts/generate_data.py
docker exec -it c360_dbt bash -c "cd /usr/app/dbt/customer360 && dbt run"
psql -h localhost -U postgres -d customer360 -f analytics/sql/01_portfolio_risk.sql   # password: customer360
```

The same queries can be saved as Metabase questions.

## Results

### 1. How much of the base is at risk? ([`01_portfolio_risk.sql`](sql/01_portfolio_risk.sql))

| Risk | Accounts | % of accounts | ARR | % of ARR | Avg health |
|---|---:|---:|---:|---:|---:|
| Critical | 15 | 7.5% | $1.67M | 4.5% | 21.2 |
| High | 31 | 15.5% | $3.77M | 10.2% | 29.2 |
| Medium | 30 | 15.0% | $5.66M | 15.2% | 41.8 |
| Low | 124 | 62.0% | $26.03M | 70.1% | 54.6 |

46 accounts (23%) are Critical or High, holding **$5.4M of ARR (15%)**. At-risk accounts are smaller than average, so they hold a smaller share of revenue than of accounts.

### 2. Where is revenue at risk concentrated? ([`02_arr_at_risk_by_tier.sql`](sql/02_arr_at_risk_by_tier.sql))

| Tier | Accounts | At risk | ARR | ARR at risk | % at risk |
|---|---:|---:|---:|---:|---:|
| Startup | 51 | 15 | $9.00M | $2.44M | 27.1% |
| SMB | 49 | 9 | $9.48M | $1.42M | 14.9% |
| Enterprise | 56 | 14 | $10.99M | $1.24M | 11.3% |
| Mid-Market | 44 | 8 | $7.66M | $0.35M | 4.6% |

**Startups carry the most revenue at risk, both in dollars and as a share**, ahead of Enterprise.

### 3. Why are accounts at risk? ([`03_risk_drivers.sql`](sql/03_risk_drivers.sql))

| Action for Critical + High accounts | Accounts | ARR |
|---|---:|---:|
| Re-engage on a new plan (no active subscription) | 44 | $4.82M |
| Resolve critical support tickets first | 1 | $0.02M |
| Feedback call (detractor NPS) | 1 | $0.60M |

**44 of the 46 at-risk accounts get the same action.** Losing an active subscription adds 35 points to the risk score, more than any other signal, and it's checked before most others in the action rules. The "reason-based" engine therefore rarely gets to use any other reason.

### 4. How much work lands on each owner? ([`04_team_workload.sql`](sql/04_team_workload.sql))

| Owner | SLA | Accounts | ARR covered |
|---|---|---:|---:|
| Head of Customer Success | 24 hours | 9 | $1.56M |
| Lifecycle / Onboarding Team | 48 hours – 7 days | 18 | $2.59M |
| Enterprise CSM | 48 hours – 14 days | 18 | $1.33M |
| Customer Success Manager | 3 – 7 days | 6 | $0.23M |
| Customer Success Team | 14 days | 8 | $2.15M |
| Enterprise CSM, Customer Success Team | **No SLA** | 65 | $14.63M |

The Head of Customer Success has 9 accounts due within 24 hours. 65 healthy accounts are still given a named owner but no SLA, because the owner rule assigns every Enterprise and Mid-Market account to a team whatever its risk. That's harmless in a work queue filtered by SLA, but it inflates the owner totals.

### 5. Do support issues affect health? ([`05_support_vs_health.sql`](sql/05_support_vs_health.sql))

| Critical tickets | Accounts | Avg health | Avg risk | % Critical or High |
|---|---:|---:|---:|---:|
| 0 | 47 | 52.4 | 21.6 | 17.0% |
| 1–2 | 126 | 45.0 | 31.8 | 25.4% |
| 3–4 | 25 | 42.3 | 34.0 | 20.0% |
| 5+ | 2 | 30.3 | 53.0 | 50.0% |

Health falls and risk rises as critical tickets pile up, as the scoring formula intends.

### 6. How does NPS relate to risk? ([`06_nps_vs_risk.sql`](sql/06_nps_vs_risk.sql))

| NPS group (average score) | Accounts | Avg health | Avg risk | % Critical or High |
|---|---:|---:|---:|---:|
| Promoter (9–10) | 7 | 65.9 | 14.7 | 14.3% |
| Passive (7–8) | 37 | 55.9 | 22.2 | 8.1% |
| Detractor (0–6) | 143 | 42.4 | 33.6 | 29.4% |
| No response | 13 | 50.0 | 19.5 | 0.0% |

Detractors carry the highest risk. But **143 of 200 accounts (72%) count as detractors**, because averaging several random 0–10 scores lands most accounts near 5. With real survey data, classifying each response first and then taking the share of detractors per account would be more robust than classifying the average.

### 7. Who is ready for expansion or referral? ([`07_expansion_candidates.sql`](sql/07_expansion_candidates.sql))

**No account qualifies for expansion**, and only 3 qualify for referral (2 Enterprise, 1 Mid-Market).

| Tier | Expansion candidates | Referral candidates | Accounts with health 80+ | Highest health score |
|---|---:|---:|---:|---:|
| Enterprise | 0 | 2 | 1 | 80.5 |
| Mid-Market | 0 | 1 | 0 | 73.0 |
| SMB | 0 | 0 | 0 | 66.0 |
| Startup | 0 | 0 | 0 | 66.3 |

The expansion rule needs a health score of 80+ **and** more than 5 sessions in the last 30 days. Only one account in 200 clears 80, and it doesn't meet the usage bar. The health score's components rarely all max out at once, so a fixed threshold of 80 is almost out of reach.

### 8. Does product adoption show in risk? ([`08_adoption_vs_risk.sql`](sql/08_adoption_vs_risk.sql))

| Sessions, last 30 days | Accounts | Avg health | Avg risk |
|---|---:|---:|---:|
| None | 1 | 25.3 | 81.0 |
| 1–5 | 155 | 47.4 | 28.3 |
| 6–15 | 44 | 42.6 | 34.5 |

Only one account had no sessions in the last 30 days, and it scores 81 (Critical). Beyond that, more sessions don't mean lower risk, because session counts are random and independent of the other signals.

## What this means for the models

Running the analyses against the marts surfaced three rules worth revisiting:

1. **Recalibrate the expansion threshold.** Set it from the actual health-score distribution (for example, the top 10%) instead of a fixed 80 that only one account in 200 reaches.
2. **Rebalance the risk drivers.** One signal (no active subscription) decides the action for 96% of at-risk accounts. Ordering the action rules by severity of each signal, or scoring each signal separately, would let the other reasons through.
3. **Classify NPS per response, not on the average.**

These are noted as next steps rather than changed, so the scores stay comparable with the documented methodology in [`docs/engineering/scoring-methodology.md`](../docs/engineering/scoring-methodology.md).
