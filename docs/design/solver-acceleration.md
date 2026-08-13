# Solver acceleration for the CLEWS LP — warm starts, benchmarks, and the outer loop

**Lane:** solver-acceleration session, branch `experiment/solver-acceleration`.
**Charter:** deliverables-plan "Investigation backlog" entry (d1e15c2): warm-started
CLEWS solves for an iterated CLEWS↔OG coupling loop.
**Status:** IN PROGRESS — setup complete; solve experiments held until the canonical
v18 PEP_PRT2 baseline finishes (its result is the cold-solve reference).

Everything here is an **engineering number** (speed, iterations). CBC cold-solve
remains the solver of record for all paper/PR numbers.

## Environment (verified 2026-08-13)

- cbc 2.10.13 (homebrew), glpk 5.0; standalone `clp` also installed.
- Both `cbc` and `clp` expose `basisI(n)` / `basisO(ut)` in their option lists
  (verified via CLI help). Empirical round-trip: pending.
- Benchmark case: `Philippines_v18_SOLVBENCH` — a copy of pristine `Philippines_v18`
  (only `genData.json`'s `osy-casename` differs). `Philippines_v18` and
  `Philippines_v18_PRTEST2` are never written.
- Reference cold solve (Base_PRT2 on PRTEST2, upstream chain): objective
  369743573.32143748, 225,823 iterations, 136.85 s wallclock, lp.lp 774 MB.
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

## 2. Warm-start mechanics (basis save/restore)

PENDING — protocol: cold-solve saving basis (`-basisO`), perturb, regenerate LP,
re-solve cold AND warm (`-basisI`), compare wall time / iterations / objective.

## 3. Benchmark table

PENDING — cold CBC / warm CBC per perturbation / HiGHS ipm+crossover (threads=12),
identical LPs, objectives to full precision. Disagreement beyond ~1e-2 absolute gets
flagged (observed degenerate-noise band ~7e-4..7e-3 on objective ~3.7e8).

Settled and not re-litigated: CBC beat HiGHS **dual simplex** 3.3× (136.9 s vs
449.7 s, objectives agree to 2e-11 relative); simplex does not parallelize; CBC is
the solver of record.

## 4. Anderson outer loop (design note)

PENDING — no implementation without Marcelo's go. Sketch: orchestrator wraps
{solve CLEWS warm → map channels → OG → emitted channels → re-perturb CLEWS} with
Anderson mixing on the small exchanged vector (energy demand, discount rate, carbon
penalty), reusing OG-Core's accelerator pattern (nu=0.2 standard).
