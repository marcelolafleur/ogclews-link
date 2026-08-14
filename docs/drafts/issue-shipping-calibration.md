# DRAFT ISSUE for EAPD-DRB/CLEWs-PHL — not posted, awaiting Marcelo's review
# Suggested labels: calibration, data-quality, transport

Title: Water transport needs the road-transport treatment: one boat type is carrying a fleet priced at 400x GDP

---

While decomposing system costs on v18.0.1 we found that the domestic shipping block is
carrying almost all of the model's money. **99.8% of all capital cost in the model sits in
one technology, `PHL_TRA_SHIP_LIQ`.** The numbers behind it don't survive contact with
fleet statistics.

## What the model currently says

All of this is in `RYT.json`, base layer (`SC_0`), and reproducible from the packaged
v18.0.1 case:

| input | value | what it implies |
|---|---|---|
| residual capacity 2020 (`RC`) | 3,940.00394, units of 10^3 vessels | a fleet of **3.94 million ships** |
| capital cost (`CC`) | 40,000 (M$ per 10^3 vessels) | **$40 million per vessel** |
| fixed cost (`FC`) | 600 | $600k per vessel per year |
| `PHL_TRA_SHIP_AMMO` capital cost | 16,000 | ammonia ships at **40% the price** of conventional |
| service demand 2020 | 393.99 x 10^9 km | unverified, same provenance |

Put together: the model values the domestic fleet at roughly **$157 trillion — about 400
times Philippine GDP** — and over the horizon it rebuilds 24 million vessels. For
comparison, MARINA's 2025 registry counts **24,278** domestic vessels (8,673 fishing,
7,129 recreational, 4,138 passenger, 2,067 cargo, 1,585 tugs/barges, 388 special-purpose,
235 tankers), plus the municipal banca fleet in BFAR's registry (order of a few hundred
thousand small craft). A realistic fleet replacement value is in the **$10–16 billion**
range. The $40M unit price fits the couple of hundred largest ships and nothing else, and
the ammonia discount is backwards — ammonia-fueled newbuilds carry a capex premium
(roughly +15–40% in the marine decarbonization literature), not a 60% discount.

The provenance trail confirms these were never sourced: `CALCULATIONS.csv`
(`CALC_PHL_V14_TURN_SHIP_STOCK`) derives the stock as "validated v13 base total capacity
x 1.000001", i.e. model-native inheritance, and we found no fleet statistic behind the
costs or the service demand.

## What this does and does not break

It does **not** contaminate scenario comparisons: no existing scenario layer touches
shipping, so the error is identical everywhere and cancels in differences. Our v18.0.1
policy-scenario results are unaffected.

It **does** make every absolute cost figure from the model meaningless, and it makes any
future scenario that changes the fleet — a fisheries sector, ferry electrification, modal
shift, green shipping — unsafe: every new boat would be booked at $40M, and the inverted
ammonia price would subsidize fuel switching. The block is a coiled spring; today only
fuel prices keep it from firing (in our solves the model rebuilds the whole fleet as
conventional despite ammonia's phantom discount).

## Suggested fix: finish the pattern you already established for road

Road transport in this model is done right — seven vehicle classes, three to five
drivetrains each, stock-turnover machinery, per-class costs. Water transport already
received the same turnover machinery in v14; it just never got real fleet data behind
it, and it remains one lump with two fuels. The fix is to bring water to parity:

1. **Split into a minimal set of classes**, mirroring road's passenger/freight logic:
   - passenger ferries (liquid + battery-electric — short fixed routes make electric real),
   - cargo coasters and tankers (liquid + ammonia at a corrected positive premium),
   - municipal fishing craft (liquid + electric outboard),
   - commercial fishing vessels (liquid),
   - recreational lumped into passenger.
   That is ~4 classes x ~2 fuels = 8 technologies — still fewer than any road class has.
2. **Keep the two fishing classes' service demand as separate demand lines.** This costs
   nothing now and makes a future fisheries sector a clean lift-out (an explicit
   subtraction) instead of a boundary archaeology project.
3. **Re-derive stocks, costs, and demands per class from observables** rather than
   inheriting the aggregate: MARINA statistical reports for counts and tonnage by type,
   BFAR registries for the municipal fleet, PSA passenger/cargo movement statistics for
   service demands, class-typical newbuild costs for CC/FC. The 394 x 10^9 km aggregate
   service demand should be replaced by the per-class derivation, not scaled.
4. **Correct the ammonia relative price** to conventional-plus-premium.

## Acceptance checks for whoever builds this

- Implied total fleet replacement value lands in the $10–16B range.
- Re-running the existing policy scenarios (BASE / COAL_PHASEOUT / RE / EV and the full
  composition) changes scenario **differences** by ~0 — proving the fix contaminates no
  existing result.
- Per-class utilization is sane against class-typical annual distances.
- Stock turnover machinery (residual decay + annual replacement ceilings) is preserved
  per class, not deleted.

We also have a static composition linter (catches bound/target contradictions in layered
scenarios before solving, built after the v18.0.0 RE-composition infeasibility) that we
are happy to share for the validation step.

Sources: MARINA 2025 Statistical Report (marina.gov.ph/wp-content/uploads/2026/03/2025-MARINA-STATISTICAL-REPORT.pdf);
MARINA 2023 Statistical Report; PortCalls summary of the 2025 registry
(portcalls.com/ph-registered-ships-increase-7-2-in-2025-at-over-24000/); BFAR municipal
fishing vessel registration statistics; PSA domestic shipping passenger and cargo
statistics; ammonia newbuild premium: DNV Maritime Forecast / Maersk Mc-Kinney Moller
Center zero-carbon fuel cost studies.
