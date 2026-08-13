# CLEWs-PHL v18 — assessment against our register, before any run

**Date:** 2026-08-13 · **Archive:** `Philippines_v18_v18.0.0_MUIO.zip`, checksum verified
against the repo's SHA256SUMS (ae9cb6fc…). Every claim below read from the case JSONs or
the build README, not assumed.

## 1. What v18 absorbed (convergence with our register — no PR needed)

| item | v18 | our register | verdict |
|---|---|---|---|
| coal capital cost | 1,604.789 | 1,605 (BNEF) | same |
| nuclear SMR capital | 8,000 | 8,000 (NREL ATB) | same |
| large-hydro life | 60 y | 60 y | same |
| coal calorific check | ~22.1 GJ/t | 22.1 (DOE) | same |
| LNG chronology | zero through 2022 | "no LNG before Apr 2023" | same point |
| onshore wind ceiling | 663.84 PJ | 664 (NREL Restricted) | same screen |
| land endowment | TAL = TAU = 295.8131 | both-sides pin (§14 item 1) | same |
| the `-10` forest reward | **PRESENT AND INTACT** — all 8 cluster techs (LNDAGRPHLC01-08), forest mode 27, -10.0 every year 2020-2053, identical across v12/v16/v18 | flagged unsourced | **MY EARLIER "REMOVED" CLAIM WAS FALSE** (2026-08-13, retracted same day): I probed LNDFORTOT, the aggregate accounting terminal, which never carried the reward in any version. Marcelo's suspicion of an error was correct — the error was in my assessment, not in v18. The -10 remains the live (still unsourced) forest value; our benchmark and sourcing work applies to v18 unchanged |
| deployment envelopes | TAMaxCI realism bounds from 2026 | (new, theirs) | good addition |
| irrigated rice water | corrected (IAR total ×8 vs source) | national ×14.4 to AQUASTAT | partial overlap |

## 2. What v18 still lacks — PR candidates, ranked by justification strength

**A. Offshore wind — the strongest item, and v18's own energy pass missed it.**
`PHL_POW_PP_WOF` TAU is still the **3,949.31 PJ placeholder** (4.8× the World Bank/ESMAP
screened resource of 823 PJ = 58 GW @ 45%), and its CF profile means **29.3%** against
ESMAP's 45–47% for the screened sites — not in the v18 update list, so inherited, not
evidence-based. Consequence demonstrated on v12: the wind build lands on the wrong
resource and the LCOE ordering flips. Sourced fix ready: cap 823, CF to the ESMAP mean.

**B. The coal-moratorium loophole persists.** The COAL_PHASEOUT layer still bans
investment only from **2031**, and the new SC_0 envelope explicitly allows 2–2.5 GW/yr
of new coal through 2030 — up to ~10–12 GW in the policy scenario's window, the same
order as the 10.2 GW our v12 solve exploited. The DOE moratorium (Oct 2020, committed
pipeline exempt) dates the ban to ~2027. One-parameter fix, demonstrated consequence.

**C. Conversion-carbon accounting (EACR).** Absent in v18. Ours is proven exact and
behavior-neutral (allocation identical to the cent; 1,474 Mt = ~25% of national CO2e on
v16), with the falsification doctrine attached (unpriced only; one-way pricing spec;
never symmetric-price-plus-penalty). Doctrine-consistent PR with the patch script ready.

**D. Discount rate.** v18 keeps 0.05; NEDA/ICC mandates 10% real for Philippine public
investment appraisal. Sourced, but behaviorally large — propose as a documented option,
their call.

**E–G (discussion, not PRs yet):** water national total (their rice fix reaches ~×8 of
source; AQUASTAT's 67.9 km³ needs ~×14 — reconcile targets); geothermal AF 0.70 vs our
DOE-derived 0.629 (compare sources); SMR 60-y life retained vs our FOAK-40 argument.

## 3. Migration warnings (for the eventual v18 run — all breaking)

1. **Tech renames**: `PHL_POW_PP_WON_T1/WOF_T1/SPV_T1` → `..._WON/WOF/SPV`. The v12↔v16
   id-stability assumption is DEAD for v18. Affects: calibrate_phl_case.py constants,
   forest_carbon_patch.py (`TEC_hjgww`), gates, mix/sankey chart tech lists.
2. **The land block is restructured** (v17 "safeguarded land account"): crop OAR differs
   from the v12 source, so our yield factors DO NOT transplant; forest TAMLL/TAMUL carry
   99999 placeholders. The -10 forest reward IS present (cluster techs, mode 27) and,
   combined with the v17 account, produces a far more plausible base forest path than
   v12's (72.3 -> peak ~97 -> 78.4 by 2053, vs v12's jump to 161): READ THE v17 LEDGER
   before porting any land item or re-deriving yields.
3. **Water base differs** (their rice correction), so our 14.4128 factor is INVALID on
   v18 — a fresh two-pass against AQUASTAT is required if we recalibrate water at all.
4. Scenario names unchanged (BASE/COAL_PHASEOUT/RE/EV); envelope machinery now occupies
   TAMaxCI SC_0, so our moratorium script must UPDATE the policy layer without clobbering
   the envelopes.

## 4. Recommendation

Offer A+B+C upstream as one well-evidenced PR (offshore wind sourcing, moratorium date,
conversion-carbon accounting), D as a documented option, E-G as issues/discussion.
Migrate and run only after Marcelo decides the PR question — if upstream takes A-C, we
run on clean v18(+PR) rather than maintaining another local calibration layer.

## 5. PROVEN (2026-08-13, evening): the v18 policy composition is INFEASIBLE as shipped

**Verdict chain:** CBC primal ground >2h without reaching feasibility; CLP dual simplex
declared primal infeasible (perturbed); layer isolation — BASE 137s optimal, +COAL_PHASEOUT
(our 2027 moratorium) 356s optimal 369,763,360.9, +EV 460s optimal 369,741,573.8, +RE
grind/timeout; elastic relaxation of all 34 RENEWABLES share rows STILL infeasible (proof
the share floor is not the cause); **HiGHS dual simplex, presolve off: Model status
Infeasible in 6.5-10.3s with a Farkas certificate of 12 rows.**

**The named collision — CORRECTED 2026-08-13 late evening (solver session's linter
acceptance test caught the first narrative's error; full-series verification confirmed):**
`NUCLEAR_CAPACITY_TARGET` (equality, members NU+NUSMR, coefficients -1) binds ONLY in
2032/2035/2050 (all other years vacuous), RHS from the RE layer: capacity = 1.2 / 2.4 /
4.8 GW. TAMaxCI[NUSMR] is OPEN (999999 placeholder) 2021-2025, zero 2026-2034, 0.3 from
2035 — so 1.2 GW by 2032 IS attainable via early building (60y life). The provable
infeasibility is the 2032->2035 TRANSITION: the 2032 EQUALITY pins capacity at exactly
1.2 (pre-building for 2035 is itself a violation), 2033-2035 permit only 0.3 GW of new
SMR, NU is zero-capped by the RE layer in all years -> max 1.5 in 2035 vs 2.4 demanded.
The Farkas ray said exactly this all along (targets 2032/2035 + NCC1 caps 2033-35 +
CAa2 accounting); the first narrative ("zero buildable before 2035") over-read a
partial-column probe — same failure shape as the -10 episode, now twice learned:
NEVER extrapolate from a partial year-range read. The 2021-2025 open 999999 window is
itself a second latent defect (unlimited SMR commissioning in years when none existed).

**Why v16 solved:** no deployment envelopes -- SMRs could build early enough to hit the
target. The v18 envelopes broke the RE scenario's own nuclear target; base-only upstream
validation cannot catch composition defects.

**Exonerated:** every item in our patch (offshore cap/CF, moratorium at 2027 or 2028,
EACR) and the RE share floor itself (26.2%-in-2026 is aggressive -- base delivers 15.7%
least-cost, ~28% max-envelope -- but it is NOT the infeasibility).

**Fix options for upstream (corrected menu; pre-2032 envelope changes fix NOTHING —
that window is already open, and the 2032 equality forbids stockpiling past 1.2):**
(a) open the 2033-2035 window specifically (>= 1.2 GW of additional buildable capacity
across those years); (b) equality -> inequality 'capacity >= target' (Tag 1 -> 0; with
the -1 multipliers UDC1 reads exactly that) — almost certainly the intended roadmap
semantics, fixes it outright, THE CLEANEST; (c) space the target years so each gap gains
enough envelope; (d) Marcelo's commissioned-capacity table (section 6.1) — re-verified
against the corrected mechanism: 2032 needs 1.2 vs 1.5 commissionable, 2033-35 transition
needs +1.2 vs 4.5, ALSO closes the spurious 2021-2025 open window. MARCELO'S COLLEAGUE
TO RULE; moratorium 2027->2028 agreed separately for our rebuild.

**Solver notes for the record:** feasible base LP: CBC 137s < HiGHS dual 450s (3.3x);
infeasible policy LP: HiGHS proves in ~10s what CBC/CLP could not settle in hours.
Diagnosis instruments that worked: layer isolation by composition, elastic relaxation
(names WHERE it binds -- here it proved a negative), Farkas dual ray (names the exact
conflicting rows). All artifacts: Philippines_v18_PRTEST2/res/{Base_PRT2,PEP_PRT2,DIAG_*},
Philippines_v18_REFLOOR/res/PEP_REFLOOR, scratchpad farkas_ray.py output.

## 6. STATUS: PARKED (Marcelo, 2026-08-13 evening)

The nuclear target/envelope collision goes to a colleague upstream; we WAIT — no
feasibility-restoring patch of ours, no further v18 policy solves, no PR submission.
The PR package (offshore + moratorium-2028 + EACR + the infeasibility certificate)
stays staged locally until the colleague's fix lands; validation solves resume on the
fixed case. Evidence frozen: Philippines_v18_PRTEST2 res/ dirs (Base_PRT2 reference
numbers final), Philippines_v18_REFLOOR, the Farkas artifacts. The moratorium change
to 2028 (DOE exemption window through 2027) is AGREED and applies at rebuild time.
Meanwhile the solver-acceleration session runs its algorithm-alternatives review and
builds the early-warning triage (see its charter).

### 6.1 Marcelo's suggested nuclear fix (2026-08-13, FYI only — do NOT apply yet)

Key reframing: TAMaxCI represents capacity COMMISSIONED, not construction starts — so a
plant "built" in 2032 was under construction from the late 2020s, and zero-before-2032
ceilings are consistent with the roadmap's construction lead times. Suggested RE-scenario
nuclear ceilings (GW/yr of commissioned capacity):

| years     | conventional nuclear | SMR |
|-----------|----------------------|-----|
| 2026-2031 | 0                    | 0   |
| 2032-2039 | 1.2                  | 0.3 |
| 2040-2053 | 1.2                  | 0.6 |

This makes the equality targets reachable (1.2 GW commissioned in 2032; 2.4 GW by 2035
via 1.2 conventional + SMR path) while keeping pre-2032 realism. It amends BOTH colliding
sides: lifts the RE layer's zero-cap on conventional nuclear from 2032, and shapes the
SC_0 SMR envelope. Belongs to the colleague's upstream fix / our rebuild — whoever
implements first should also re-run the equality-vs-bounds linter check on the result.
