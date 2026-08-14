# GOLD baseline — Philippines v18.0.1 + agreed corrections (2026-08-14)

**Case:** `Philippines_v18_GOLD` = pristine v18.0.1 (archive checksum c8b57aca…, verified
against repo SHA256SUMS and publication manifest) + the three agreed corrections applied by
`calibrate_v18_energy_and_carbon.py` @ CLEWs-PHL 965ee53: offshore 823 PJ cap + CF 0.45
rescale; coal moratorium **2028** (DOE 2024b exemption window, pre-2028 envelope-governed);
unpriced conversion-carbon EACR. Upstream v18.0.1 brings the nuclear-caps fix (RE layer:
NU 1.2 + SMR 0.3 GW/yr for 2032-34, base inheritance after) and the land-water closure
(cluster TAL=TAU pins; irrigation efficiency 0.38 at the delivery boundary).

**Preflight (all passed before any solve):** composition linter (solver session's
`preflight_composition.py`) 0 errors on all five compositions of both pristine v18.0.1 and
GOLD; HiGHS 120s triage per generated LP (no infeasibility); environment fingerprints
printed (CBC 2.10.13, GLPK 5.0, MUIOGO .venv). Five cbc record solves ran CONCURRENTLY
(timings carry memory-bandwidth contention).

## Layered battery — objective decomposition (ogclews-link channel style)

| run | composition | objective | Δ vs base | wall |
|---|---|---|---|---|
| GOLD_BASE | BASE | 369,743,573.76858455 | — | 452s |
| GOLD_CP | +COAL_PHASEOUT | 369,762,636.65183932 | +19,062.88 | 676s |
| GOLD_RE | +RE | 369,754,434.60797173 | +10,860.84 | 757s |
| GOLD_EV | +EV | 369,741,574.29423273 | −1,999.47 | 757s |
| GOLD_PEP | full stack | 369,768,776.18807554 | +25,202.42 | 795s |

Sum of singles +27,924.25 vs stack +25,202.42 → **interaction −2,721.83 (sub-additive:
the policies partially do each other's work).** GOLD_PEP is, per the record, the first
solved full v18 policy composition (v18.0.0's was Farkas-proven infeasible).

## Physical contributions (cumulative 2020-2053 unless noted)

| quantity | BASE | +CP | +RE | +EV | PEP |
|---|---|---|---|---|---|
| CO2e combustion (Mt) | 7,311 | 5,412 | 5,651 | 7,452 | 4,777 |
| Δ vs base (Mt) | — | −1,899 | −1,660 | **+141** | −2,534 |
| new coal 2028+ (GW) | 41.7 | **0** | 18.9 | 46.1 | **0** |
| nuclear 2032/35/50 (GW) | 0/0/0 | 0/0/1.3 | 1.2/2.4/4.8 | 0/0/0 | 1.2/2.4/4.8 |
| RE share 2026/30/40 (%) | 15.7/13.1/28.9 | 15.5/13.0/59.5 | 26.2/35.0/50.0 | 15.0/12.3/30.4 | 26.2/35.0/58.8 |
| offshore max activity (PJ) | 0 | 492 | 40 | 0 | 491 |

Emissions decomposition: singles sum −3,418 vs stack −2,534 → abatement interaction +884
(overlapping abatement, consistent with the cost sub-additivity). The EV layer ALONE is
emissions-positive (+141 Mt: electrified transport on a coal-heavy grid) and
cost-negative — it needs the other layers to decarbonize its electricity.

## Gates

- Offshore ≤ 823 PJ every run, every year: PASS (max 492).
- New coal from 2028 in CP/PEP: exactly 0: PASS. Pre-2028 within the envelope years, but
  NOTE: the SC_0 envelope's 2023/2025 cells are 9999 open sentinels (upstream quirk, also
  in v18.0.0) — pre-2028 coal builds concentrate there (15.3 GW in CP). Discussion item
  for upstream, not a patch defect.
- Nuclear equality 1.2/2.4/4.8 at 2032/35/50 in RE and PEP: PASS exactly (constraint binds).
- RE share at floor 26.2%/35% in 2026/2030 for RE and PEP: PASS exactly (floor binds).
- Land closure: cluster pins hold by construction (TAL=TAU).
- **Conversion carbon: FLAGGED, not passed.** Booked series = −104 Mt, identical in all
  five runs. Two findings: (1) the land block is fully decoupled from the energy layers
  under the closure (identical across runs); (2) the v18.0.1 forest path is NET-GROWING,
  so the symmetric EACR credits growth at the 292 tCO2/ha STOCK rate — which our own
  doctrine forbids treating as a real credit (growth accrues at the FRL removal rate,
  6.81 tCO2e/ha/yr). Accounting-only (unpriced, cannot distort allocation), but the −104
  MUST NOT be quoted as a result. Before the coupled run uses land carbon: rework as
  one-way flow (deforestation at stock rate, growth at removal rate) per the documented
  redesign. Combustion CO2e above excludes this series.

## Status

Gold baseline BLESSED for the coupled-run pipeline with the conversion-carbon series
excluded pending the one-way redesign. Reference numbers final; artifacts in
`Philippines_v18_GOLD/res/GOLD_*` (cbc.log traces, results.txt, csv/, lp.lp).
