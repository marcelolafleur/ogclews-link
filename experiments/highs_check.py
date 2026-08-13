#!/usr/bin/env python3
"""HiGHS checks on a CLEWS lp.lp, via the isolated .venv-highs venv.

Modes:
  presolve <lp>            read model, run presolve only, report status/reductions.
                           Fast infeasibility verdict without simplex/ipm iterations.
  solve <lp> [threads]     full solve, solver=ipm with run_crossover=on (benchmark
                           column 3). Reports status, objective (full precision),
                           iteration counts, wall time.

Read-only on the LP file. Engineering numbers only.
Run: .venv-highs/bin/python experiments/highs_check.py presolve <path/to/lp.lp>
"""
import sys, time

import highspy


def load(path):
    h = highspy.Highs()
    h.setOptionValue("output_flag", True)
    s0 = time.monotonic()
    st = h.readModel(path)
    dt = time.monotonic() - s0
    if st != highspy.HighsStatus.kOk:
        raise SystemExit(f"readModel failed: {st}")
    lp = h.getLp()
    print(f"read ok in {dt:.1f}s: {lp.num_row_} rows, {lp.num_col_} cols", flush=True)
    return h


def presolve(path):
    h = load(path)
    s0 = time.monotonic()
    st = h.presolve()
    dt = time.monotonic() - s0
    print(f"presolve returned {st} in {dt:.1f}s")
    mps = h.getModelPresolveStatus()
    print(f"model presolve status: {mps}")
    # kReducedToEmpty -> solved by presolve; kInfeasible -> proven infeasible here
    try:
        red = h.getPresolvedLp()
        print(f"presolved size: {red.num_row_} rows, {red.num_col_} cols")
    except Exception as e:
        print(f"(no presolved LP available: {e})")


def solve(path, threads=12):
    h = load(path)
    h.setOptionValue("solver", "ipm")
    h.setOptionValue("run_crossover", "on")
    h.setOptionValue("threads", int(threads))
    s0 = time.monotonic()
    h.run()
    dt = time.monotonic() - s0
    info = h.getInfo()
    status = h.getModelStatus()
    print(f"status: {h.modelStatusToString(status)}")
    print(f"objective: {info.objective_function_value!r}")
    print(f"wall: {dt:.1f}s  ipm_iters: {info.ipm_iteration_count}  "
          f"crossover_iters: {info.crossover_iteration_count}  "
          f"simplex_iters: {info.simplex_iteration_count}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    mode, lp = sys.argv[1], sys.argv[2]
    if mode == "presolve":
        presolve(lp)
    elif mode == "solve":
        solve(lp, *(sys.argv[3:4] or [12]))
    else:
        raise SystemExit(__doc__)
