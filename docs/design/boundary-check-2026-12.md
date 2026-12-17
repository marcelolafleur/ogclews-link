# Boundary check, December 2026: what the linker expects vs what its neighbours provide

Read-only check, 2026-12-09, against: MUIOGO main 69403e89, CLEWs-PHL main f07911f (newest model
vIS4C), OG-Core 0.25.5 (OG-ETH's pin 9d8814fb), OG-ETH main 66d3113 (7 industries, PR #112),
OG-PHL `calib/multi-industry-remittances` 5b6e7da (8 industries). No model was solved.

## Summary

| Boundary | Verdict |
|---|---|
| CLEWS result files | **Holds** |
| OG-Core functions and parameters | **Holds** |
| How each country's baseline is built | **Does not hold**: the linker rebuilds demographics its own way |
| Solver warm starts | The linker does not use the ones the countries ship |
| Tests that guard the country boundary | **False assurance**: they read the fork's stale `main` |

## 1. CLEWS result files: holds

The linker's contract is `PREFLIGHT_STEMS` in `oglink/muiogo_run.py`: ten result files, each tied to
the channel that needs it. MUIOGO main writes all ten. `CommodityMarginalPrice.csv` (needed by the
electricity price) has the layout the linker reads (`r, f, y, CommodityMarginalPrice`; written by
`API/Classes/Case/CommodityPrice.py`). Results from older MUIOGO versions lack that one file and need
their result files regenerated (no new solve). The newest Philippine model (vIS4C) keeps the names the
Philippine country setup uses: 74 `PHL_POW_*` plants, `PHL_HOU_ELE` and `PHL_HOU_ELEF`, CO2e and PM2_5.

Methods note: MUIOGO's commodity price is the balance-row dual "undiscounted" to each year with the
case's discount rate and a mid-year convention (`price * (1 + DR) ** (y - start + 0.5)`), so any
discount-rate question reaches the electricity price through this.

## 2. OG-Core functions and parameters: holds

In OG-Core 0.25.5 every function the linker's OG side calls exists with the arguments it passes
(`runner`, `TPI.run_TPI`, `Specifications`, `safe_read_pickle`, `output_plots.lambda_labels`, and
`demographics.get_pop_objs/get_pop/get_fert/get_mort/get_imm_rates`). All twenty parameters the
channels read or change exist after loading OG-ETH's calibration, with sensible shapes. Ability `e`
is time x age x income group (320 x 80 x 7); the health channel already indexes it that way.

## 3. How each country's baseline is built: does not hold

The linker does not run a country's own build. `og_runner._build_baseline_specs` loads OG-Core
defaults, the country's default file and its multi-industry overlay (the same as the country), then
`_demog.baseline_pop` **downloads demographics again and overwrites the country's calibrated ones**,
with `final_data_year = start_year + 1`, no `fixper`, and no income-group demographic gradients.

| Country | Its own demographics | What the linker's rebuild drops |
|---|---|---|
| OG-ETH (main) | window to 2098 (`DEMOG_FINAL_DATA_YEAR`), population held from T-1 (`fixper`), income-group gradients | all three: different data window, no fixper, no gradients |
| OG-PHL (8-industry branch) | window start-1 to start+1, income-group gradients | the gradients |

So a coupled baseline is not the country's calibrated baseline, and it is internally inconsistent:
OG-ETH derives other parameters from its demographics (the transfer, remittance and family-transfer
allocation paths, the scales behind `chi_n`), which the overwrite leaves built for a population the
model no longer has. OG-ETH's changelog shows the fixper alone moves the long-run firm return from
2.74% to 2.67%.

Why the linker re-downloads: partly to obtain the raw birth, death and migration rates the health
channel needs (`_pop_aux`). The design question for the methods work is how to keep the country's own
demographics and take the health channel's rates from the same source.

## 4. Warm starts

Both countries ship a warm-start seed (`ogeth/warm_start.py`, `ogphl/warm_start.py`, each with
`data/ss_warm_start.pkl`) and their own runs call `warm_start.enable()`. The linker does not. This does
not change the model, only how reliably and quickly it solves. Worth matching.

## 5. Tests that guard the country boundary: false assurance

`tests/test_aggregation.py::_committed_source` reads a country repo's `origin/main`, treating it as the
stable upstream. On this machine `origin` is the personal fork. For OG-ETH the fork's main is 198
commits behind EAPD-DRB and still holds the old 4-industry placeholder, so the electricity-position
test passed against an outdated calibration (it expects industry 1; the merged calibration has
electricity at industry 2). Fix: prefer an `upstream` remote when one exists.

## Not checked here

Transition-path output keys the reports read, and channel behaviour on the new calibrations: those
need solves, which this check deliberately avoided.

## Resolution (2026-12-09)

Sections 3 and 4 are resolved by design rather than patched: the link no longer needs to build a
country's baseline. `--og-baseline <solved run folder>` couples to a run as its owner built and solved it
(the country's own script, or a MUIOGO OG run, including the user's adjustments): the OG side exports the
run's saved model and results without rebuilding or re-solving (`og_runner load-baseline`), reforms start
from a copy of that saved model, and every change -- channels and the health shock -- is a direct
assignment. The population, calibration and solver aids (warm start included) are therefore whatever the
baseline run used. The health channel downloads only its raw rates (`_demog.health_rates`), never the
model's population. Verified on OG-ETH's 7-industry baseline without solving: the export took under 2
seconds, the reform's population is identical to the calibrated one, and a 300-death health shock moved
mortality by about 5e-6.

Found during that verification and fixed: the OG side looked for the industry and good lists only at a
country package's top level, which OG-ETH does not use, so every energy channel would have skipped for
Ethiopia even though the link-side model list called it couplable. Both lookups now also read
`<pkg>.constants` (`og_runner._country_dicts`); Ethiopia's electricity resolves to industry 2, good 1.

Section 5 resolved: the tests now read a country's official repo (`upstream/main`) before its fork, and
Ethiopia's expected electricity position is 2; with the old expectation the test now fails, as it should.
The OG-ETH fork's `main` was also brought up to date (it was 198 commits behind; every country fork
lagged its official repo, since a fork's `main` never updates itself).

Warm start: switched on by default for reform solves (`og_runner._enable_country_warm_start`; off with
`--no-warm-start`). OG-Core first seeds a reform from the baseline's own solution
(`reform_use_baseline_solution`, on by default and in OG-ETH's model); the country's warm start is what it
falls back to.

Still open: the health marginal is computed with OG-Core's plain demographics, without the country's
income-group differences.
