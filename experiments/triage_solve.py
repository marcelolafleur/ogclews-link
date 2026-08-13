#!/usr/bin/env python3
"""Triage solve: fast feasibility screen for a CLEWS LP, BEFORE any long CBC solve.

Rationale (2026-08-13 episode): CBC's default primal path burned 2 h on an
infeasible policy LP without a verdict; HiGHS dual simplex with presolve off
proved the same infeasibility in 6.5-10.3 s. Solver ranking is verdict-dependent,
so the run harness should call this between LP generation and cbc.

Usage:
  .venv-highs/bin/python triage_solve.py <lp.lp> [time_budget_s=120] [threads=1]

Exit codes (machine-usable):
  0 = OPTIMAL        (feasible; objective printed — proceed to CBC for the record)
  2 = INFEASIBLE     (proven — do NOT start a long CBC solve)
  4 = UNBOUNDED
  3 = UNDECIDED      (time budget hit; prints iteration count so far)
  1 = error (bad file, etc.)

Engineering tool: the triage objective is never a number of record.
"""
import sys, time

import highspy


def triage(path, budget=120.0, threads=1):
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    s0 = time.monotonic()
    if h.readModel(path) != highspy.HighsStatus.kOk:
        print(f"TRIAGE ERROR: cannot read {path}")
        return 1
    t_read = time.monotonic() - s0
    h.setOptionValue("solver", "simplex")
    h.setOptionValue("simplex_strategy", 1)   # dual simplex
    h.setOptionValue("presolve", "off")       # empirically faster to an infeasibility proof here
    h.setOptionValue("time_limit", float(budget))
    h.setOptionValue("threads", int(threads))
    s0 = time.monotonic()
    h.run()
    t_solve = time.monotonic() - s0
    status = h.getModelStatus()
    name = h.modelStatusToString(status)
    info = h.getInfo()
    iters = info.simplex_iteration_count
    if status == highspy.HighsModelStatus.kInfeasible:
        print(f"TRIAGE VERDICT: INFEASIBLE (proven) in {t_solve:.1f}s "
              f"(+{t_read:.1f}s read), {iters} iterations — do not start a long CBC solve")
        return 2
    if status == highspy.HighsModelStatus.kOptimal:
        print(f"TRIAGE VERDICT: OPTIMAL {info.objective_function_value!r} in {t_solve:.1f}s "
              f"(+{t_read:.1f}s read), {iters} iterations — objective is NOT a number of record")
        return 0
    if status == highspy.HighsModelStatus.kUnbounded:
        print(f"TRIAGE VERDICT: UNBOUNDED in {t_solve:.1f}s — model defect, report it")
        return 4
    print(f"TRIAGE VERDICT: UNDECIDED ({name}) after {t_solve:.1f}s budget, "
          f"{iters} iterations — no proof either way; proceed with caution/timeboxed CBC")
    return 3


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    budget = float(sys.argv[2]) if len(sys.argv) > 2 else 120.0
    threads = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    sys.exit(triage(sys.argv[1], budget, threads))
