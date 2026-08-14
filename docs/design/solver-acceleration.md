# Solver acceleration for the CLEWS LP — warm starts, benchmarks, and the outer loop

**Lane:** solver-acceleration session, branch `experiment/solver-acceleration`.
**Charter:** deliverables-plan "Investigation backlog" entry (d1e15c2): warm-started
CLEWS solves for an iterated CLEWS↔OG coupling loop.
**Status:** IN PROGRESS — setup complete; solve experiments held until the canonical
v18 PEP_PRT2 baseline finishes (its result is the cold-solve reference).

Everything here is an **engineering number** (speed, iterations). CBC cold-solve
remains the solver of record for all paper/PR numbers.

**Scope ruling (Marcelo, 2026-08-13, via the authoring session; deliverables-plan
b418b71):** the papers discuss the integration channels and their economics only —
no solution-algorithm detail ever (Anderson, warm starts, solver names all excluded
from the manuscripts). **This document is therefore the canonical, complete
engineering record** for this material, not a feeder into the paper; a MUIOGO-facing
technical note may grow from it. At most, measured results might someday earn one
conceptual sentence in the paper roadmap — Marcelo's call at that time. (This
supersedes the charter's "candidate paragraph for the methods paper" line.)

## Environment (verified 2026-08-13)

- cbc 2.10.13 (homebrew), glpk 5.0; standalone `clp` also installed.
- Both `cbc` and `clp` expose `basisI(n)` / `basisO(ut)` in their option lists
  (verified via CLI help). Empirical round-trip: pending.
- Benchmark case: `Philippines_v18_SOLVBENCH` — a copy of pristine `Philippines_v18`
  (only `genData.json`'s `osy-casename` differs). `Philippines_v18` and
  `Philippines_v18_PRTEST2` are never written.
- Reference cold solve (Base_PRT2 on PRTEST2, upstream chain): objective
  369743573.32143748, 225,823 iterations, 136.85 s wallclock, lp.lp 774 MB.
- **Baseline redefinition (coordinator, 2026-08-13 ~17:00):** the planned second
  anchor — cbc cold on PEP_PRT2 (BASE+COAL_PHASEOUT+RE+EV) — is DEAD as a benchmark
  reference: the composition is suspected **infeasible as shipped in v18** (CLP dual
  simplex verdict "Primal infeasible" on the same lp.lp; cbc hit the harness's 2 h
  timeout still in phase 1; BASE+RE alone times out at 1200 s while base solves in
  ~140 s; upstream validated base-only, so this shipped unnoticed; root-cause
  hypothesis: v18 deployment envelopes vs. the RE share floor, knife-edge ~28% vs a
  26.2% 2026 floor). Never benchmark against a possibly-infeasible LP — phase-1
  grind time is meaningless. Cold reference stays **Base_PRT2**; a second reference
  LP (REFLOOR composition, rebased RE floor) is pending the coordinator's
  diagnostics and Marcelo's ruling. Consequence for the plan: experiments 1–3 run on
  the **BASE composition** of SOLVBENCH + perturbations (unaffected by the PEP
  finding); the policy-composition benchmark column waits for a feasible
  composition.
- **Diagnostics outcome (coordinator, 2026-08-13 evening):** innocence matrix
  complete — base, coal, and EV layers all innocent; **the RE layer alone is
  guilty**. Useful cold-solve data points from the diagnostics (clp dual simplex,
  single-threaded, machine under 2–3-way contention): DIAG_CP (BASE+COAL_PHASEOUT)
  optimal 369,763,360.9 in 342 s; DIAG_EV (BASE+EV) optimal 369,741,573.8 in 460 s.
  HiGHS 1.15.1 presolve on both PEP LPs: reduces 791,326→~216,957 rows in ~7 s, no
  infeasibility proof (null verdict); PRTEST2 vs REFLOOR LPs differ by only 17
  nonzeros. Elastic relaxation (slacks on the 34 RENEWABLES UDC rows, penalty
  1e6/PJ, HiGHS 8 threads) running in the coordinator's lane — its slack pattern is
  the infeasibility certificate + per-year deficits + a HiGHS benchmark point.
- Harness: `experiments/solve_bench.py` (split genlp/solve, adapted from the ieem
  session's `solve_v18_headless.py`); perturbations: `experiments/perturb_case.py`.
- HiGHS: highspy in `.venv-highs` (isolated venv in this worktree, python 3.9).

## Perturbation knobs (the og→clews emitted channels)

| Emitter | Case file | Key | Base value |
|---|---|---|---|
| emit_discount_rate | `R.json` | `DR` → `SC_0[0].value` | 0.05 |
| emit_energy_demand | `RYC.json` | `SAD` → per-commodity year rows | case demands |
| emit_carbon_penalty | `RYE.json` | `EP` → per-emission year rows | 0 (no carbon price in the case) |

## 1. LP name stability across regenerations

PENDING — diff of the first ~1000 lines of two independently regenerated lp.lp files
for the same case/run composition. A basis can only transfer if row/column names match.

Preliminary (read-only inspection of Base_PRT2's lp.lp, 2026-08-13): glpsol --wlp
emits fully **symbolic, content-derived names** — e.g.
`DiscountedSalvageValue(RE1,PHL_PRO_IMP_UR,2020)` — indexed by the OSeMOSYS sets,
not positional labels. Names should therefore be identical across regenerations of
the same case (the empirical diff remains the confirmation). The LP is 13,356,747
lines / 774 MB; the solution file carries 1,677,355 named entries.

**MEASURED (SOLVBENCH, two independent regenerations of the BASE composition,
runs NAMES_A/NAMES_B):**
- Regeneration is **not byte-stable**: `data.txt` is byte-identical, but
  `preprocessData` (DataFileClass.py:1657) iterates Python sets whose order varies
  per process (string-hash randomization), so `data_processed.txt` emits
  `MODExTECHNOLOGYperFUELout`-style set tuples in different order, and the two
  lp.lp files differ in 14.6M diff lines (term order within rows) at identical
  byte count. Countermeasure if byte-stability is ever needed (e.g. LP patching,
  §6.2): pin `PYTHONHASHSEED` for the generating process.
- **All names are stable**: the row-name sets (791,244) and the full unique name
  token sets (1,677,254) are IDENTICAL across the two regenerations — only
  ordering permutes. Basis files reference names, so basis transfer survives the
  nondeterminism.
- Full-chain regeneration cost: generate 2.1 s + preprocess 0.01 s + glpsol --wlp
  31.3 s ≈ **33.5 s** — vs ~137-169 s cold solve. The solve dominates (§6.2 Amdahl
  answer: warm-start savings are real; below ~34 s per re-solve, regeneration
  becomes the floor and direct LP patching becomes the next lever).
- Cold anchor on SOLVBENCH: NAMES_A optimal **369743573.3** (identical to the
  Base_PRT2 reference — the copy is faithful), 241,101 iterations, 168.7 s wall
  under light contention; basis file (`-basisO`) written, 59.8 MB.

## 2. Warm-start mechanics (basis save/restore)

PENDING — protocol: cold-solve saving basis (`-basisO`), perturb, regenerate LP,
re-solve cold AND warm (`-basisI`), compare wall time / iterations / objective.

Interim evidence (2026-08-13/14): the first warm attempt (NAMES_B from NAMES_A's
basis, `cbc <lp> -basisI <bas> solve`) was lost to an overnight machine sleep, but
its log showed the imported basis landing cbc near-optimal within ~26k iterations
followed by 160k+ cleanup iterations — suspicion: cbc's presolve degrades an
imported original-space basis (backlog 6.4). Controlled same-LP pair
(cold control vs warm) re-running clean; presolve-avoiding variants queued:
`cbc <lp> -basisI <bas> -presolve off -dualSimplex …` and standalone
`clp <lp> -basisI <bas> -dualsimplex`. (cbc accepts clp verbs — coordinator tip.)

**MEASURED — the naive warm path is counterproductive, 19× (controlled same-LP
pair, idle machine, 2026-08-14):**

| NAMES_B (identical LP) | wall | iterations | objective |
|---|---|---|---|
| cold `cbc <lp> solve` | **129.9 s** | 222,027 | 369743573.32361239 |
| warm `cbc <lp> -basisI <bas> solve` | **2,480.2 s** | 358,231 | 369743573.32368320 |

The imported original-space basis (59.8 MB, from an optimal solve of the SAME LP
content) makes cbc **19× slower with 61% more iterations**. Mechanism consistent
with 6.4: cold cbc presolves 791k→217k rows and solves the reduced model; with an
imported basis the solve runs against the full space and/or a degraded crash
start. VERDICT: never use `-basisI … solve` on this family. Warm-start viability
now rests on the explicit-algorithm variants (V2 cbc `-presolve off -dualSimplex`,
V3 standalone clp `-dualsimplex`), measured next. (The warm objective is also a
third distinct vertex draw within the noise band.)

**Basis-file forensics (no-solve, 2026-08-14):** `-basisO` writes a proper
name-keyed MPS BAS file (`XL <column> <row>` pairs; 460,767 lines for this LP) —
not positional. All referenced names exist in both LPs (name sets proven
identical). Yet V3 (clp `-basisI -dualsimplex` on NAMES_B) showed the same
grinding trajectory as the naive path before being aborted for machine
contention: near-optimal objective immediately, ~10k primal / ~185k dual
infeasibilities at 27k iterations. **RESOLVED (2026-08-14) — warm-starting WORKS; presolve was the killer.**
Discriminating tests, idle machine:

| Test | Command core | Wall | Iterations |
|---|---|---|---|
| A→A, presolve ON | `clp <lp> -basisI <bas> -dualsimplex` | 99 s | 51,206 |
| A→A, presolve OFF | `clp <lp> -presolve off -basisI <bas> -dualsimplex` | **7 s** | **0** |
| A→B (reordered twin), presolve OFF | same | **7 s** | **0** |

**The verified warm-start recipe for this family:**
```
clp <lp.lp> -presolve off -basisI <basis.bas> -dualsimplex \
    -printingOptions all -solution <out.txt>
```
with the basis produced by the solver of record's own run:
`cbc <lp.lp> solve … -basisO <basis.bas>` (cbc postsolves the basis to original
space correctly; it is a name-keyed MPS BAS file, so it survives the
regeneration term-reordering, which only permutes order — names proven
identical). ~7 s wall vs 129.9 s cold on identical LP content (~19×), and the
7 s is almost entirely reading the 774 MB lp.lp — the solve itself is 0.43 s.
COIN's presolve is what destroys an imported basis (both in cbc's `solve` path,
19× slower than cold, and in clp with presolve on, 51k iterations); with
presolve off the import is perfect.

**Vertex identity (the 6.1 stabilizer claim, proven for the identical-LP case):**
warm B lands on A's EXACT vertex — solution distance to A's cold solution:
relative L2 6.7e-15, 104/1,677,254 entries differ, all at the 1e-6
print-precision floor. Compare cold-vs-cold on the same pair: 61,161 entries
changed, 18× activity swings. **Warm-starting eliminates the vertex lottery.**
Perturbed-LP behavior (nonzero but small iteration counts expected) is
experiments 2–3, next.

### Reference LP families (never mix in one reproducibility row)

**v18.0.0 family** (SOLVBENCH, PRTEST2): base objective 369743573.32±2.2e-3 —
the anchor set in §6.1. Current benchmark series runs here.

**v18.0.1 GOLD family** (Philippines_v18_GOLD = v18.0.1 + coordinator's three
corrections, moratorium 2028; coordinator battery 2026-08-14, cbc 2.10.13,
**5 solves concurrent → timings carry ~5× memory-bandwidth contention**):

| Run | Objective | Wall |
|---|---|---|
| GOLD_BASE | 369743573.76858455 | 452 s |
| GOLD_CP | 369762636.65183932 | 676 s |
| GOLD_RE | 369754434.60797173 | 757 s |
| GOLD_EV | 369741574.29423273 | 757 s |
| GOLD_PEP | 369768776.18807554 | 795 s (first-ever solved full v18 policy composition) |

Base objective is +0.45 vs the v18.0.0 family — REAL (the v18.0.1 land-water
closure), so the two families are different populations. Objective decomposition
closes: singles sum +27,924.3 vs stack +25,202.4, interaction −2,721.8
(sub-additive). Decision-table reference rows rebase to GOLD after the current
SOLVBENCH series completes.

Coordinator's degeneracy observation to cross-check (planned): booked
conversion-carbon is IDENTICAL (−104 Mt) across all five GOLD runs — reading:
the v18.0.1 cluster pins collapsed the old land degeneracy and decoupled the
land block from the energy layers. Falsifiable via solution_distance.py on
land-tech activities across the five GOLD results (near-identical expected;
a large distance falsifies the decoupling reading).

### Decision table (assembling — engineering numbers, this hardware, this LP family)

| Verdict needed | LP type | Recommended | Flags | Expected time | Evidence |
|---|---|---|---|---|---|
| Optimum of record | base, cold | **CBC default** | `cbc <lp> solve -printing all -solu <f>` | ~137–169 s | Base_PRT2 136.9 s; NAMES_A 168.8 s |
| Optimum, cold | policy composition | CBC default | as above | ~342–460 s (clp dual observed) | DIAG_CP 342 s, DIAG_EV 460 s |
| Fast feasibility screen | any | **HiGHS dual, presolve off, 120 s budget** | `triage_solve.py <lp>` | infeasible proof 6.5–10.3 s; feasible → undecided at budget | 3a; triage tool |
| Infeasibility proof | any | HiGHS dual simplex, presolve off | as 3a | seconds | 3a |
| Infeasibility LOCALIZATION | any | elastic relaxation (penalized slacks) | model-side | ~6.5 s observed | coordinator, 2026-08-13 |
| Optimum, perturbed re-solve | any | PENDING exp 2–3 (warm CBC/clp variants) | — | — | — |
| Static screen, no solve | composition | **preflight_composition.py** | milliseconds | ms | §7.2 acceptance |

## 2a. Perturbation series (experiments 2–3) — warm vs cold on emitter-shaped changes

Protocol per knob: perturb SOLVBENCH SC_0 → regenerate LP → cold cbc (record) →
warm clp (presolve off, basis from the unperturbed NAMES_A record solve) →
three-way solution distances → reset. Script:
`experiments/run_perturbation_series.sh`.

| Perturbation | Cold cbc | Warm clp (presolve off, basisI) | Objective |
|---|---|---|---|
| DR 0.05→0.052 (emit_discount_rate) | 156.4 s, 229,248 iters | **1.1 s solve, 859 iters** (~8 s wall incl. 774 MB read) | both 356975004.3 |
| demand ×1.02 (emit_energy_demand) | PENDING — first attempt killed at 51+ min (contention with the coupled session's 7-worker OG run stretched a ~156 s solve beyond usefulness); clean re-run queued for the next calm window | — | — |
| carbon 0→50 (emit_carbon_penalty) | PENDING — same window | — | — |

**DR stability three-way** (the 6.1 test on a genuinely changed LP): vs the
unperturbed base vertex, cold changes 92,398 entries (5.51%, L2 1.054e6); warm
changes 39,099 (2.33%, L2 1.050e6). The L2 mass — the genuine economic response
to the DR change — is transmitted identically; cold adds ~53k entries of pure
vertex-lottery churn on top. **Warm-starting transmits the real response and
suppresses >half the spurious movement.** Cold-vs-warm on the perturbed LP:
62,869 entries differ at relative L2 8.4e-5 (different vertices of the perturbed
optimal face; warm picks the vertex-continuous one).

**Loop per-iteration cost (DR-shaped change): ~8 s warm vs ~156 s cold (~20×),
with the residual dominated by LP file I/O — the §6.2 patching idea would attack
exactly that.**

## 3. Benchmark table

PENDING — cold CBC / warm CBC per perturbation / HiGHS ipm+crossover (threads=12),
identical LPs, objectives to full precision. Disagreement beyond ~1e-2 absolute gets
flagged (observed degenerate-noise band ~7e-4..7e-3 on objective ~3.7e8).

Settled and not re-litigated: CBC beat HiGHS **dual simplex** 3.3× (136.9 s vs
449.7 s, objectives agree to 2e-11 relative); simplex does not parallelize; CBC is
the solver of record.

### 3a. Rows banked from the 2026-08-13 infeasibility episode (coordinator's logs, all preserved)

Root cause of the v18 PEP infeasibility, proven via Farkas ray (coordinator commit
66140bd): the RE layer's NUCLEAR_CAPACITY_TARGET **equality** (1.2 GW by 2032, 2.4
by 2035, DOE roadmap) collides with TAMaxCI[NU]=0 all years + v18's SC_0 envelope
TAMaxCI[NUSMR]=0 through 2034 — zero nuclear buildable before 2035, 1.2 GW demanded
in 2032. The Farkas ray is exactly those 12 rows. RE share floor, land account, and
the whole patch layer: exonerated. v16 solved because envelopes did not exist yet.

| Task | CBC (primal, default) | CLP dual simplex | HiGHS dual simplex |
|---|---|---|---|
| Solve feasible base LP to optimality | **136.9 s** | — | 449.7 s (3.3× slower) |
| Prove the policy LP infeasible | 2 h, **no verdict** (timeout) | ~10 min to a perturbed claim | **6.5–10.3 s** (presolve off) |

**Headline: solver ranking is verdict-dependent.** The best optimizer (CBC) is the
worst infeasibility detector on this LP family, by three orders of magnitude.
Diagnosis-instrument ranking from the episode: layer isolation → elastic relaxation
→ Farkas ray; the elastic solve proved a *negative* (floor not the cause) in 6.5 s.

**Orchestrator design rule (adopted for §4/§5):** in an iterated coupling loop,
every perturbed LP gets a cheap feasibility screen (HiGHS dual simplex, presolve
off, seconds) BEFORE the warm CBC re-solve — a perturbation that tips the case
infeasible would otherwise cost hours of blind phase-1 grind. This also covers the
emitted-channel edge cases (e.g. a large carbon penalty or demand shift pushing
against envelopes).

## 4. Anderson outer loop (design note)

PENDING — no implementation without Marcelo's go. Sketch: orchestrator wraps
{solve CLEWS warm → map channels → OG → emitted channels → re-perturb CLEWS} with
Anderson mixing on the small exchanged vector (energy demand, discount rate, carbon
penalty), reusing OG-Core's accelerator pattern (nu=0.2 standard).

Pedigree worth citing in the note: this loop is structurally identical to
self-consistent field (SCF) iteration in electronic-structure codes, whose standard
accelerator (DIIS/Pulay mixing) *is* Anderson acceleration. Transferable SCF
practice: short mixing history (3–8 iterates), damped plain iterations before
Anderson switches on, restart the history when the residual jumps.

## 5. Additions beyond the charter (from the 2026-08-13 physics/quantum survey)

Two ideas adopted into the plan; neither is implemented yet.

**(a) Inexact-solve tolerance schedule for the outer loop.** Standard practice in
inexact Newton and SCF codes: early outer iterations do not need full-precision
inner solves — tolerance tightens as the fixed point approaches. For the coupling
loop this means early CLEWS re-solves may accept loose optimality (or an approximate
first-order solve), with full CBC precision only for the final iteration(s), whose
result is the only one anything downstream consumes. Potentially a larger win than
the warm start itself; composes with it. Benchmark hook: measure CBC wall time vs.
optimality tolerance (`-primalTolerance`/`-dualTolerance` or iteration caps) on the
perturbed LPs.

**(b) PDLP / GPU first-order solves as the warm-start fallback.** Restarted PDHG
(Google's PDLP / cuPDLP line) is a primal-dual first-order method that scales to
LPs far larger than ours and warm-starts trivially — the primal-dual iterate carries
over directly, with none of the basis-transfer fragility (no dependence on stable
row/column names). Low precision per iterate, which is exactly what the tolerance
schedule in (a) wants for early iterations. Role here: fallback/hybrid if experiment
1 finds LP names unstable across regenerations or basis restore fails on this LP —
PDLP for early loop iterations, CBC cold for the final authoritative solve (CBC-cold
stays solver of record regardless).

Also on the record from the same survey: quantum approaches (annealing/QAOA/quantum
IPMs) are not applicable to this problem — 410k continuous variables at ~3e-11
relative precision is the worst profile for all of them (QUBO methods need binary
encodings and penalty constraints; quantum LP solvers pay polynomially in 1/ε), and
LP is in P so only polynomial speedups exist even in principle. Revisit only if the
CLEWS side ever grows discrete unit-commitment-style decisions.

## 6. Expanded experiment backlog (adopted 2026-08-13, Marcelo)

In priority order:

**6.1 MEASURED (first data point, 2026-08-14):** two clean cold CBC solves of the
same BASE LP content (NAMES_A vs NAMES_B — identical name sets, term order
permuted) land on **materially different optima**: objectives 369743573.32375342
vs 369743573.32361239 (Δ1.4e-4 absolute, 4e-13 relative) but **61,161 solution
entries differ (3.65%)**, relative L2 8.4e-5, and single activities swing 18×
(RateOfActivity(RE1,12,MINPRCPHL,1,2033): 404.86 → 7,542.37). The degenerate
optimal face is wide. Consequences: (a) any emitted channel reading activities
from a degenerate group carries thousands-of-units solver noise between loop
iterations before any perturbation; (b) tech/mode-level activity values quoted
from ANY single record solve of this family are solver-arbitrary within the
optimal face — only aggregates pinned by the optimum are stable; (c) warm starts
as the stabilizer is now a testable, motivated hypothesis, not speculation.
(Also observed: 2 of 1,677,254 names absent from one solution file — parse/print
edge, immaterial, noted for honesty.)

**Objective reproducibility anchor set** (same degenerate family, three
independent cold CBC solves of the v18.0.0 BASE LP; coordinator bookkeeping,
2026-08-14): NAMES_B 369743573.32361239 · Base_PRT2 369743573.32143748 · upstream
v18.0.0 record 369743573.32256168 — span 2.2e-3 absolute, ~6e-12 relative. The
OBJECTIVE is reproducible to ~1e-11 relative across vertex-lottery draws; the
disaggregates are not. This pair of facts is the whole degeneracy story in two
numbers.

Downstream adoption (coordinator, same date): the GOLD battery's contribution
table now separates PINNED quantities (objective; binding-constraint holds —
moratorium coal, offshore cap, RE floor) from DEGENERACY-SENSITIVE disaggregates,
with water/precip modes flagged as vertex-lottery territory; the EACR
booked-carbon series (reads the forest allocation path; v18.0.1 pins cluster
totals via TAL=TAU but the within-cluster mode split may stay degenerate) gets a
skeptical eye, with solution_distance.py on standby for a same-LP pair if a
number looks vertex-dependent.

**6.1 Solution stability under degeneracy (the sleeper).** This LP is degenerate
(degenerate shadow prices are on the coordination facts list; objective noise band
~7e-4..7e-3). Degenerate LPs have many optimal vertices; a *cold* re-solve after a
small perturbation can land on a different optimum — same objective, different
activity levels. The coupling loop reads activity levels through the mapped
channels, so optimum-hopping injects noise into the exchanged vector and can stall
the outer Anderson iteration. Warm starts walk from the previous vertex and should
land nearby. Measure: solution-vector distance (L2/Linf/changed-count on matched
columns, via `experiments/solution_distance.py`) across perturbed re-solves, cold
vs warm. If warm starts stabilize the selected optimum, warm-starting becomes a
*convergence/correctness* argument, not just a speed one.

**6.2 Loop-time Amdahl breakdown + direct LP patching.** Time every stage of the
chain (createCaseRun → generateDatafile → preprocess → glpsol --wlp → solve). If
LP generation dominates, a warm solve saves little total loop time. Countermove:
the three perturbations touch a small, known coefficient set (DR → objective
discounting; demand → constraint RHS; carbon penalty → objective terms), so
prototype patching lp.lp directly and skip regeneration — which also guarantees
row/column name stability by construction.

**6.3 Perturbation-size map.** Warm-start payoff vs magnitude and direction
(±0.1%, ±1%, ±5% demand; DR up/down; carbon 0→10/50/100). Output: the lookup the
future orchestrator uses to decide when a warm start pays.

**6.4 Presolve × basis interaction; clp vs cbc.** A saved basis maps to original
columns, but presolve rewrites the model (removed ~72% of rows on Base_PRT2) — the
basis may not survive, or may force presolve off at its own cost. Measure
warm+presolve / warm−presolve / cold+presolve. Race standalone `clp` against `cbc`
for the warm re-solve (cbc is a MIP wrapper; may add overhead on a pure LP).

**6.5 Tolerance-schedule curve (concretizes §5a).** CBC wall time vs
`-primalTolerance`/`-dualTolerance` on perturbed LPs, with the objective error each
tolerance buys — the empirical basis for the inexact-outer-loop schedule.

**Diagnostic proposals relayed to the coordinator (their lane, 2026-08-13):**
elastic relaxation of the RE-floor rows (feasible-by-construction solve whose
nonzero slacks name the violating years and magnitudes); HiGHS presolve-only
infeasibility verdict on the PEP lp.lp (minutes, third independent solver); λ
bisection on the floor for the max feasible trajectory.

## 7. Early-warning triage (workstream 2 — "how would we have caught this sooner")

**7.1 `experiments/triage_solve.py`** — fast feasibility screen, called between LP
generation and any long CBC solve. HiGHS dual simplex, presolve off, default 120 s
budget, single thread. Exit codes: 0 optimal / 2 infeasible-proven / 3 undecided /
4 unbounded. On this family an infeasibility proof takes 6.5–10.3 s; the 2026-08-13
defect would have cost seconds instead of two hours. Verified on toy
feasible/infeasible LPs (correct verdicts + exit codes); big-LP timing pending.

**7.2 `experiments/preflight_composition.py`** — static composition linter, no
solve, milliseconds. Reads the case JSONs, merges active scenario layers
(coordinator-verified semantics: SC_0 first, explicit overrides, None inherits,
≥9999 = open sentinel), then checks: (a) per-year UDC attainability from capacity
envelopes; (b) **binding-year path transitions** for UDC equalities (the check that
catches the v18 defect); (c) vacuous rows with nonzero RHS; (d) TAL>TAU crossings;
(e) AEL emission caps with no EAR coverage. Activity-dependent (CAM) constraint
years are reported as skipped, not guessed.

**Acceptance (2026-08-13):** exactly 1 error on `BASE+RE` and on the full PEP
composition — the true defect — and 0 errors on BASE, BASE+COAL_PHASEOUT, BASE+EV
(all known-solvable).

**Root-cause CORRECTION found by the linter build (reported to the coordinator
before anything else, per ground rules):** the recorded story ("zero nuclear
buildable before 2035 vs 1.2 GW demanded in 2032") does not match the shipped
data. TAMaxCI[NUSMR] is OPEN (999999) in 2021–2025, non-target-year UDC2 rows are
vacuous (multipliers and RHS all zero), and OperationalLife is 60 y — so hitting
exactly 1.2 GW in 2032 is attainable via early builds. The provable collision is
the **roadmap spacing**: the 2032 equality pins capacity to exactly 1.2, and only
0.3 GW is buildable in 2033–2035, so the 2035 demand of 2.4 is unreachable (max
1.5). Remediation implication: an envelope fix must open 2033–2035 specifically;
pre-2032 changes fix nothing; UDC1 (≤) with these negative multipliers reads
"capacity ≥ target" and is likely the intended roadmap semantics.

**Linter design lesson (encoded in the code):** a UDC2 row with all-zero
multipliers and zero RHS is vacuous and pins nothing — anchoring path transitions
on vacuous years fabricates errors (my first implementation did; so does any
narrative that treats non-target years as binding).
