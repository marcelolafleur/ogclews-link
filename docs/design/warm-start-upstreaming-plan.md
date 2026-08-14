# Upstreaming plan: warm-start solves, triage, and the composition linter

**Status:** PLANNING (Marcelo's direction, 2026-08-14). Nothing outward-facing has
happened: no issues filed, no branches pushed, no PRs opened. Every outward step
below is gated on Marcelo's explicit per-action authorization.

**What we are shipping:** the three verified capabilities from
`solver-acceleration.md`, with full test/validation treatment:
1. **Composition preflight linter** (`preflight_composition.py`) — static,
   no-solve, milliseconds; caught the v18 nuclear defect; production-proven twice
   (green-lit the v18.0.1 fix; exercised again for the PR battery).
2. **Triage solve** (`triage_solve.py`) — fast feasibility screen between LP
   generation and cbc; proves infeasibility in 6.5–10.3 s where cbc burned 2 h.
3. **Warm-start basis machinery** — `-basisO` on record solves (free), warm
   re-solve via dual simplex with presolve off: 0-iteration transfer on
   unchanged LPs, 859 iterations / ~1 s on a DR-perturbed LP (vs 229k / 156 s
   cold), exact-vertex reproduction (kills the vertex lottery).

## Where each piece lands (the split)

**MUIOGO (`EAPD-DRB/MUIOGO`) — the solve chain lives there.** Their CONTRIBUTING
is issue-first: issue with acceptance criteria → feature branch
`feature/<issue>-desc` off `main` → PR into `EAPD-DRB/MUIOGO:main`, tests
required for behavior changes, one issue per PR. So this is **three separate
upstream PRs**, in value order:

- **MUIOGO-PR-A: composition preflight linter.** Standalone, no new
  dependencies, no behavior change to solves (pure pre-solve validation) —
  lowest-risk lead PR that builds credibility for the other two. Port
  `preflight_composition.py` into the API layer + pytest port of the 4-case
  synthetic acceptance suite (`test_preflight_composition.py`). Track:
  Stability.
- **MUIOGO-PR-B: warm-start basis save/restore.** `-basisO` on the record
  solve; a warm re-solve entry point (dual simplex, presolve off, `-basisI`);
  the 19× naive-path caution documented. Integration point:
  `OsemosysClass`/`DataFileClass` (the cbc/glpsol chain). Track: Integration.
- **MUIOGO-PR-C: triage solve.** Needs a dependency decision (highspy) — see
  open questions. Track: Stability.

**ogclews-link (our repo) — the loop lives there.** `clews_driver.py` grows a
warm re-solve mode that uses MUIOGO's basis machinery per loop iteration; the
Anderson outer loop remains design-note-only until Marcelo greenlights
implementation. This lands on a branch off `main` AFTER the MUIOGO side is
settled (the driver should call the upstreamed interface, not a private fork).

## Pre-PR verification checklist (must pass before any issue is filed)

- [ ] **DEM and CARB perturbation rows** (series running now) — the evidence
      table must cover all three emitter shapes, not one.
- [ ] **cbc-as-clp warm variant**: test `cbc <lp> -presolve off -basisI <bas>
      -dualSimplex …` — cbc accepts clp verbs; if this round-trips at 0
      iterations, PR-B needs NO new binary (MUIOGO already resolves cbc) and
      the clp-binary question disappears. One small solve; calm window.
- [ ] **Solution-format compatibility**: does `generateCSVfromCBC` parse the
      warm solve's solution file? (clp `-printingOptions all -solution` vs
      cbc `-printing all -solu`.) CPU-trivial check against existing SOLVBENCH
      artifacts. If incompatible and cbc-as-clp works, moot; else write the
      converter.
- [ ] **Small-case hermetic test**: a minimal solvable synthetic case (extend
      the linter test fixture) that runs the full chain in seconds — cold +
      basisO → perturb → regen → warm → assert objective tolerance, iteration
      ceiling, vertex identity. This is what upstream CI can actually run.
- [ ] **PHL-scale validation record**: the solver-acceleration.md numbers
      (full-precision objectives, iteration counts, the three-way distance
      evidence, the 19× caution, machine specs) assembled as the PR's
      validation appendix.

## Worktree strategy (tidy; nothing clobbered)

- **MUIOGO dev worktree — YES, needed:** the live install
  (`~/muiogoai/MUIOGO`, detached at 928a13bb, clean) is a production
  installation with the web server, its venv, and all case data; development
  never happens there. Create
  `git -C ~/muiogoai/MUIOGO worktree add ~/Projects/MUIOGO-solveraccel main`
  (feature branches off it per issue), with its **own venv** built inside the
  new worktree (never touch the live `.venv`; per-worktree env is the house
  rule). Case data stays in the live install; hermetic tests use the synthetic
  fixture, not DataStorage.
- **ogclews-link — no new worktree yet:** `~/Projects/ogclews-link-solvers`
  (this worktree) keeps the evidence, tools, and this plan. The eventual
  driver-integration branch forks off `main` when the MUIOGO interface is
  settled.

## Sequencing and authorization gates

1. NOW: finish the perturbation series (running); complete the verification
   checklist items that need no calm window (solution-format check).
2. Calm window (coordinator schedules): cbc-as-clp variant + any missed rows +
   held timing columns (ipm/PDLP/triage timing — those feed the decision table,
   not the PRs).
3. Build the MUIOGO dev worktree; port linter + tests; implement PR-A; then
   PR-B machinery + hermetic chain test; PR-C last.
4. Draft the three upstream ISSUES (scope + acceptance criteria) and the PR
   bodies in plain language (house rules: user-impact first, minimal jargon,
   no AI attribution anywhere). → **Marcelo reviews the drafts.**
5. **GATE (Marcelo, per action):** file issue A → push branch A → open PR A;
   repeat per PR. Coordinator loops in on upstream relations (they filed
   CLEWs-PHL#3/#4; the linter already has a public mention).

## Open questions for Marcelo

1. **Triage dependency:** highspy as an optional extra in MUIOGO (feature
   degrades gracefully when absent), or skip PR-C and keep triage an
   ogclews-link-side tool? (If cbc-as-clp works for basis I/O, PR-B has no
   dependency question — only PR-C does.)
2. **Anderson loop:** does "work toward a real PR" greenlight implementing the
   ogclews-link loop driver now, or does the Anderson orchestrator stay
   design-note until the MUIOGO side lands? (Recommendation: the latter —
   smaller reviewable steps.)
3. **PR-A first?** Recommendation: yes — the linter is standalone,
   production-proven, and the easiest for maintainers to accept; it opens the
   conversation before the behavior-changing PRs arrive.
