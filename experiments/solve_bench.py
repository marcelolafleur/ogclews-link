#!/usr/bin/env python3
"""Warm-start benchmark driver for the CLEWS LP (solver-acceleration lane).

Drives the same headless chain as experiments/solve_v18_headless.py (MUIOGO API ->
createCaseRun -> generateDatafile -> preprocess -> glpsol --check --wlp) but splits
LP generation from solving, so the same LP can be solved cold, warm (basis restore),
or by HiGHS, with wall time / iterations / objective captured per solve.

Case: Philippines_v18_SOLVBENCH only (a patched copy of pristine Philippines_v18).
This script refuses to run against any other case. Engineering numbers only —
CBC-cold remains the solver of record for all paper/PR numbers.

Usage:
  MUIOGO/.venv/bin/python solve_bench.py genlp  <run_name> [scenario ...]
  MUIOGO/.venv/bin/python solve_bench.py cbc    <run_name> [--basis-in F] [--basis-out F] [--label L]
"""
import json, shutil, subprocess, sys, time, types
from datetime import date
from pathlib import Path

MUIOGO = Path("/Users/marcelolafleur/muiogoai/MUIOGO")
CASE = "Philippines_v18_SOLVBENCH"          # hard-coded on purpose; do not parameterize
MODEL_FILE = MUIOGO / "WebAPP" / "SOLVERs" / "model.v.5.4.txt"
CASE_DIR = MUIOGO / "WebAPP" / "DataStorage" / CASE
BENCH_LOG = Path(__file__).resolve().parent / "bench_timings.jsonl"

dotenv_stub = types.ModuleType("dotenv")
dotenv_stub.load_dotenv = lambda *a, **k: None
sys.modules.setdefault("dotenv", dotenv_stub)
sys.path.insert(0, str(MUIOGO / "API"))
from Classes.Case.DataFileClass import DataFile          # noqa: E402
from Classes.Case.OsemosysClass import Osemosys          # noqa: E402


def record(entry):
    entry["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(BENCH_LOG, "a") as f:
        f.write(json.dumps(entry) + "\n")
    print(json.dumps(entry, indent=2), flush=True)


def find(binname, folder_attr, model):
    folder = getattr(model, folder_attr, None)
    b = Osemosys._find_solver_binary(Path(folder).resolve(), binname, recursive=False) if folder else None
    return str(b) if b else shutil.which(binname)


def genlp(run_name, active):
    """createCaseRun + datafile + preprocess + glpsol --wlp. No solve."""
    model = DataFile(CASE)
    assert model.genData["osy-casename"] == CASE, model.genData["osy-casename"]
    run = CASE_DIR / "res" / run_name
    if run.exists():
        raise SystemExit(f"refusing to replace existing run: {run}")
    scenarios = [{"ScenarioId": s["ScenarioId"], "Scenario": s["Scenario"],
                  "Desc": s.get("Desc", ""), "Active": s["Scenario"] in active}
                 for s in model.genData["osy-scenarios"]]
    resp = model.createCaseRun(run_name, {
        "Case": run_name, "CaseId": f"CS_{CASE}_{run_name}",
        "Desc": "solver-acceleration benchmark (engineering numbers only)",
        "Runtime": date.today().isoformat(), "Scenarios": scenarios})
    if resp.get("status_code") != "success":
        raise SystemExit(json.dumps(resp, indent=2))
    t = {}
    s0 = time.monotonic(); model.generateDatafile(run_name); t["generate"] = time.monotonic() - s0
    s0 = time.monotonic(); model.preprocessData(run / "data.txt", run / "data_processed.txt"); t["preprocess"] = time.monotonic() - s0
    glpsol = find("glpsol", "glpkFolder", model)
    s0 = time.monotonic()
    chk = subprocess.run([glpsol, "--check", "-m", str(MODEL_FILE),
                          "-d", str(run / "data_processed.txt"), "--wlp", str(run / "lp.lp")],
                         capture_output=True, text=True, timeout=1800)
    t["glpsol_wlp"] = time.monotonic() - s0
    if chk.returncode != 0 or not (run / "lp.lp").is_file():
        raise SystemExit(chk.stdout[-4000:] + chk.stderr[-4000:])
    record({"op": "genlp", "run": run_name, "active": sorted(active), "timings": t,
            "lp_bytes": (run / "lp.lp").stat().st_size})


def parse_cbc_log(text):
    out = {}
    for line in text.splitlines():
        if line.startswith("Optimal objective"):
            # "Optimal objective 369743573.3 - 225823 iterations time 128.372, Presolve 1.40"
            parts = line.split()
            out["objective_log"] = parts[2]
            if "iterations" in line:
                out["iterations"] = int(parts[parts.index("iterations") - 1])
    return out


def parse_solu_objective(results_txt):
    # line 1: "Optimal - objective value 369743573.32143748"
    first = results_txt.read_text().splitlines()[0]
    return first, float(first.rsplit(None, 1)[-1])


def cbc_solve(run_name, basis_in=None, basis_out=None, label=None):
    model = DataFile(CASE)
    run = CASE_DIR / "res" / run_name
    lp = run / "lp.lp"
    if not lp.is_file():
        raise SystemExit(f"no lp.lp in {run}; run genlp first")
    cbc = find("cbc", "cbcFolder", model)
    tag = label or ("warm" if basis_in else "cold")
    solu = run / f"results_{tag}.txt"
    logf = run / f"cbc_{tag}.log"
    args = [cbc, str(lp)]
    if basis_in:
        args += ["-basisI", str(basis_in)]
    args += ["solve", "-printing", "all", "-solu", str(solu)]
    if basis_out:
        args += ["-basisO", str(basis_out)]
    s0 = time.monotonic()
    with open(logf, "w") as log:
        r = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, text=True, timeout=7200)
    wall = time.monotonic() - s0
    if r.returncode != 0 or not solu.is_file():
        raise SystemExit(f"cbc failed rc={r.returncode}, see {logf}")
    status, obj = parse_solu_objective(solu)
    entry = {"op": "cbc", "run": run_name, "label": tag, "args": args[1:],
             "wall_s": round(wall, 2), "status": status, "objective": repr(obj)}
    entry.update(parse_cbc_log(logf.read_text()))
    if basis_out:
        bo = Path(basis_out)
        entry["basis_out_bytes"] = bo.stat().st_size if bo.is_file() else None
    record(entry)
    if not status.startswith("Optimal"):
        raise SystemExit(f"not optimal: {status}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    cmd, run_name, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    if cmd == "genlp":
        genlp(run_name, set(rest) or {"BASE"})
    elif cmd == "cbc":
        kw = {}
        it = iter(rest)
        for a in it:
            if a == "--basis-in":
                kw["basis_in"] = next(it)
            elif a == "--basis-out":
                kw["basis_out"] = next(it)
            elif a == "--label":
                kw["label"] = next(it)
            else:
                raise SystemExit(f"unknown arg {a}")
        cbc_solve(run_name, **kw)
    else:
        raise SystemExit(__doc__)
