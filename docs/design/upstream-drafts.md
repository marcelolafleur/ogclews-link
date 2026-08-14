# Upstream drafts — for Marcelo's review before anything is filed

Per the house rules: plain language, user-impact first, no AI attribution
anywhere. Nothing below has been posted. Each item needs Marcelo's explicit
go, one action at a time (file issue → push branch → open PR).

---

## Issue A (MUIOGO): Catch impossible scenario compositions before the solver runs

**Suggested labels:** Track: Stability

**Body draft:**

When a scenario composition is infeasible because of a data conflict — for
example, a capacity-target constraint that demands more build-out between two
target years than the investment envelopes allow — the solver gives no useful
signal. CBC can run for hours and time out without a verdict, and the user
just sees a run that never finishes. We hit exactly this with a real country
case: a nuclear capacity roadmap (1.2 GW by 2032, 2.4 by 2035) collided with
envelopes that allowed only 0.3 GW of build between 2032 and 2035. Three
different LP solvers needed minutes to hours to say "infeasible", and none of
them said why.

The conflict is provable from the case JSONs alone, in milliseconds, before
any solver starts. I propose a static composition preflight that checks, for
the merged scenario layers the run would actually use:

- capacity-target constraints against what the envelopes make attainable,
  both per-year and between consecutive target years (the transition check is
  the one that catches the case above);
- constraint rows that demand a nonzero target while every member multiplier
  is zero (0 = c — always infeasible, always a data-entry mistake);
- activity lower bounds set above upper bounds;
- emission caps on emissions that no technology emits (the cap binds nothing
  — almost certainly a mistake, reported as a warning).

Findings that are provable impossibilities are errors; anything that depends
on activity variables is reported as "skipped", never guessed, so a clean
report is trustworthy and an error report means the run cannot succeed as
data'd.

**Acceptance criteria:**
- A module in the API layer that takes a case directory plus a scenario
  composition and returns structured findings (errors / warnings / skipped),
  with a small CLI for standalone use.
- Unit tests covering: the real defect shape (target spacing vs envelopes), a
  plausible-but-wrong fix (opening the envelope before the first target — the
  equality pin makes that irrelevant), a feasible control that must report
  zero errors, and the vacuous-row case.
- No behavior change to any existing code path; the linter is advisory and
  opt-in.
- No new dependencies.

**Validation available:** exercised against a real country case where it
flags exactly the shipped defect (later confirmed by the solver's
infeasibility certificate and fixed upstream in the case data), and returns
zero errors on five known-solvable compositions of the same case.

---

## PR A body draft (opens after issue A is accepted; `Closes #<A>`)

Adds `Classes/Case/CompositionPreflight.py` and its test suite.

What it does for a user: if a scenario combination cannot possibly solve
because the case data contradicts itself, they find out in milliseconds with
a message that names the constraint, the years, and the magnitudes — instead
of watching a solver hang for hours with no explanation.

How it works, briefly: it merges the scenario layers the run would use
(explicit values override, missing values inherit), then does interval
arithmetic on capacity bounds against every user-defined constraint's
targets. Between consecutive binding years of an equality it also checks the
transition: capacity pinned at both ends can rise at most by what the
envelopes let you build in the gap. Anything not provable statically is
reported as skipped rather than guessed.

Tests: five cases — the real defect shape, the "fix" that doesn't fix it, a
feasible control, the vacuous-row contradiction, and scenario-name
validation. All synthetic and hermetic (temp dirs, no case data needed); the
suite runs in well under a second.

No new dependencies, no changes to existing code paths.

---

## Issue B (MUIOGO) — SKETCH ONLY, matures after the perturbation series
completes: Save the optimal basis on record solves and support warm re-solves

One-line pitch: a solved run's basis is free to save (`-basisO`) and lets a
re-solve of a lightly perturbed case finish in seconds instead of minutes
(measured: 859 simplex iterations / ~1 s vs 229k / 156 s on a real
country-case LP after a discount-rate change), while also making re-solve
results reproducible vertex-to-vertex instead of landing on an arbitrary
optimum of a degenerate face. Requires the presolve-off dual-simplex path for
the warm re-solve (the naive import path is 19x SLOWER — measured — and the
PR documents that trap). Open dependency question: whether the warm re-solve
can run through cbc's clp-verb pathway (single binary) — verification pending
a calm benchmarking window.

## Issue C (MUIOGO) — SKETCH ONLY: fast feasibility triage before long solves

One-line pitch: a 120-second budget dual-simplex screen that proves
infeasibility in seconds on this LP family (6.5–10.3 s measured) where cbc
burns hours without a verdict; wired between LP generation and the record
solve. Dependency question for maintainers: HiGHS (highspy) as an optional
extra with graceful degradation, or not at all.
