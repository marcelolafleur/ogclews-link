While decomposing system costs on v18.0.1 we found that 99.8% of all capital cost in the model sits in one technology: `PHL_TRA_SHIP_LIQ`. The inputs behind it (`RYT.json`, base layer):

| input | value | implies |
|---|---|---|
| residual capacity 2020 | 3,940.00394 (10³ vessels) | a fleet of 3.94 million ships |
| capital cost | 40,000 (M$ per 10³ vessels) | $40 million per vessel |
| fixed cost | 600 | $600k per vessel per year |
| `PHL_TRA_SHIP_AMMO` capital cost | 16,000 | ammonia ships at 40% the price of conventional |
| service demand 2020 | 393.99 × 10⁹ km | unverified, same provenance |

Together these value the domestic fleet at about $157 trillion — 400× Philippine GDP — and the model rebuilds 24 million vessels over the horizon. MARINA's 2025 registry counts 24,278 domestic vessels (8,673 fishing, 4,138 passenger, 2,067 cargo, 235 tankers, rest smaller categories); BFAR's municipal registry adds a few hundred thousand small craft. A realistic fleet replacement value is $10–16 billion. The $40M unit price fits only the largest ships, and the ammonia discount is backwards: ammonia newbuilds carry a premium (+15–40% in the literature), not a 60% discount.

Provenance dead-ends: `CALCULATIONS.csv` (`CALC_PHL_V14_TURN_SHIP_STOCK`) derives the stock as "validated v13 base total capacity × 1.000001" — model-native, with no fleet statistic behind the stock, the costs, or the service demand.

**What breaks and what doesn't.** Scenario comparisons are safe: no scenario touches shipping, so the error cancels in differences. But every absolute cost figure is meaningless, and any scenario that changes the fleet — fisheries, ferry electrification, green shipping — is unsafe: each new boat books at $40M and the inverted ammonia price subsidizes fuel switching.

**Suggested fix: give water the road treatment.** Road transport is done right here — seven vehicle classes, per-class costs, stock turnover. Ships got the turnover machinery in v14 but never real fleet data. Concretely:

1. Split into ~4 classes: passenger ferries (liquid + battery-electric), cargo/tankers (liquid + ammonia at a corrected premium), municipal fishing craft (liquid + electric outboard), commercial fishing vessels. Lump recreational into passenger.
2. Keep the two fishing classes' service demand as separate demand lines, so a future fisheries sector can lift them out with a clean subtraction.
3. Re-derive stocks, costs, and demands per class from MARINA / BFAR / PSA data. Don't scale the inherited aggregate — replace it.
4. Correct the ammonia price to conventional-plus-premium.

**Acceptance checks:** implied fleet value lands in $10–16B; re-running the existing scenarios changes scenario differences by ≈0; per-class utilization is sane against typical annual distances; the turnover machinery survives per class. We have a static composition linter (built after the v18.0.0 RE-composition infeasibility) we can share for validation.

Sources: [MARINA 2025 Statistical Report](https://marina.gov.ph/wp-content/uploads/2026/03/2025-MARINA-STATISTICAL-REPORT.pdf); MARINA 2023 Statistical Report; BFAR municipal vessel registrations; PSA domestic shipping passenger/cargo statistics; DNV Maritime Forecast and Maersk Mc-Kinney Møller Center studies for the ammonia premium.
