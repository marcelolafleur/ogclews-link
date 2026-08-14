# The shipping cost defect (PHL_TRA_SHIP_LIQ/_AMMO) — diagnosis and calibration fix proposal
2026-08-14 · found while decomposing the GOLD objective; fisheries-extension risk confirmed.

## Exactly what is wrong (three defects, all verified in v18.0.1 case data)

1. **The fleet stock is unsourced and ~160x the registry.** Residual capacity 2020 =
   3,940.00394 units of 10^3 vessels = 3.94 MILLION vessels. MARINA's 2025 registry:
   24,278 domestic vessels; adding BFAR-class municipal bancas the national motorized
   fleet is ~300-500k. Provenance (CALCULATIONS.csv row CALC_PHL_V14_TURN_SHIP_STOCK)
   dead-ends at "v13 base total capacity x 1.000001, model-native" — inherited, never
   reconciled with any fleet statistic.
2. **The unit cost is a cargo-ship price applied to everything.** CC = 40,000 M$ per
   10^3 vessels = $40M per vessel, FC = $600k/vessel/yr. $40M fits the ~235 tankers and
   large cargo ships; the fleet median is a small craft costing $10^3-10^6.
   Stock x unit cost => fleet replacement value $157.6 TRILLION (~400x Philippine GDP;
   reality ~$10-16B). This single block is 99.8% of all model capital cost.
3. **The alternative-fuel ship is priced BELOW conventional.** CC_AMMO = 16,000 vs
   CC_LIQ = 40,000 — inverted: ammonia-fueled newbuilds carry a capex PREMIUM
   (~+15-40% in the marine decarbonization literature). Any fuel-switching scenario is
   subsidized by this inversion.

Why it has been harmless so far: no policy layer touches shipping, so the error is
identical across scenarios and cancels in every difference. Why it stops being harmless:
any scenario that changes FLEET SIZE or FLEET MIX — a fisheries sector, modal shift,
ammonia transition — routes its costs through these numbers and inherits the full error.

## Proposed fix (minimal-surface, keeps the demand/turnover chain intact)

The stock series, turnover ceilings, and service demand are internally consistent in
their own units; rescaling them would break the calibrated chain. Fix the MONEY per
model-unit instead, anchored to observable fleet economics:

- **CC_LIQ:** target national fleet replacement value V / stock 3,940 units.
  With V ~= $12B (midpoint of the $10-16B derivation above): CC_LIQ = 3.05 M$/unit
  (from 40,000 -> ~3.0; a ~13,000x correction).
- **FC_LIQ:** preserve the FC/CC ratio (1.5%/yr): ~0.046.
- **CC_AMMO:** conventional + ammonia premium (+30% midpoint): ~3.9-4.0 (fixes the
  inversion); FC_AMMO proportional.
- **V refinement before application:** derive from MARINA 2025 GT-by-class x $/GT plus
  BFAR banca counts — one afternoon of sourcing; V enters the script as a named,
  cited constant. [PENDING: Marcelo's go + V source refinement]

Consequences when applied: scenario DIFFERENCES unchanged (verified logic: shipping
untouched by layers); absolute objective drops ~99%; total-cost figures become
meaningful for the first time; fisheries extension becomes safe to build. Requires
re-patch of GOLD + battery re-run (~15 min, machinery in place).

## Status

DIAGNOSED, fix designed, NOT applied — awaiting Marcelo's ruling on (a) applying to our
calibration layer now vs (b) reporting upstream first and waiting, and on the V
derivation depth. Upstream report item drafted either way (joins the coal-envelope 9999
sentinels and the E-G discussion list).
