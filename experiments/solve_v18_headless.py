#!/usr/bin/env python3
"""Solve Base_PRT2 (BASE) and PEP_PRT2 (BASE+COAL_PHASEOUT+RE+EV) on Philippines_v18_PRTEST2,
using the same headless chain as upstream's solve_philippines_v18_energy_inputs.py."""
import json, shutil, subprocess, sys, time, types
from datetime import date
from pathlib import Path

MUIOGO = Path("/Users/marcelolafleur/muiogoai/MUIOGO")
CASE = "Philippines_v18_PRTEST2"
MODEL_FILE = MUIOGO / "WebAPP" / "SOLVERs" / "model.v.5.4.txt"

dotenv_stub = types.ModuleType("dotenv")
dotenv_stub.load_dotenv = lambda *a, **k: None
sys.modules.setdefault("dotenv", dotenv_stub)
sys.path.insert(0, str(MUIOGO / "API"))
from Classes.Case.DataFileClass import DataFile
from Classes.Case.OsemosysClass import Osemosys

case_dir = MUIOGO / "WebAPP" / "DataStorage" / CASE

def find(binname, folder_attr, model):
    folder = getattr(model, folder_attr, None)
    b = Osemosys._find_solver_binary(Path(folder).resolve(), binname, recursive=False) if folder else None
    return str(b) if b else shutil.which(binname)

def solve(run_name, active):
    model = DataFile(CASE)
    run = case_dir / "res" / run_name
    if run.exists():
        raise SystemExit(f"refusing to replace existing run: {run}")
    scenarios = [{"ScenarioId": s["ScenarioId"], "Scenario": s["Scenario"],
                  "Desc": s.get("Desc", ""), "Active": s["Scenario"] in active}
                 for s in model.genData["osy-scenarios"]]
    resp = model.createCaseRun(run_name, {
        "Case": run_name, "CaseId": f"CS_{CASE}_{run_name}",
        "Desc": "PR validation solve (fixed moratorium layer: envelope inherited pre-2027)",
        "Runtime": date.today().isoformat(), "Scenarios": scenarios})
    if resp.get("status_code") != "success":
        raise SystemExit(json.dumps(resp, indent=2))
    t = {}
    s0 = time.monotonic(); model.generateDatafile(run_name); t["generate"] = time.monotonic() - s0
    s0 = time.monotonic(); model.preprocessData(run / "data.txt", run / "data_processed.txt"); t["preprocess"] = time.monotonic() - s0

    glpsol = find("glpsol", "glpkFolder", model)
    cbc = find("cbc", "cbcFolder", model)
    if not glpsol or not cbc:
        raise SystemExit(f"solver missing: glpsol={glpsol} cbc={cbc}")

    s0 = time.monotonic()
    chk = subprocess.run([glpsol, "--check", "-m", str(MODEL_FILE),
                          "-d", str(run / "data_processed.txt"), "--wlp", str(run / "lp.lp")],
                         capture_output=True, text=True, timeout=1800)
    t["glpsol_wlp"] = time.monotonic() - s0
    if chk.returncode != 0 or not (run / "lp.lp").is_file():
        raise SystemExit(chk.stdout[-4000:] + chk.stderr[-4000:])

    log = open(run / "cbc.log", "w")
    s0 = time.monotonic()
    solved = subprocess.run([cbc, str(run / "lp.lp"), "solve", "-printing", "all",
                             "-solu", str(run / "results.txt")],
                            stdout=log, stderr=subprocess.STDOUT, text=True, timeout=7200)
    t["cbc_solve"] = time.monotonic() - s0
    log.close()
    if solved.returncode != 0 or not (run / "results.txt").is_file():
        raise SystemExit(f"cbc failed rc={solved.returncode}, see {run}/cbc.log")
    status = (run / "results.txt").read_text().splitlines()[0]
    if not status.startswith("Optimal"):
        raise SystemExit(f"not optimal: {status}")

    s0 = time.monotonic(); model.generateCSVfromCBC(run / "data.txt", run / "results.txt", run); t["csv"] = time.monotonic() - s0
    s0 = time.monotonic(); model.generateResultsViewer(run_name); t["viewer"] = time.monotonic() - s0
    print(f"== {run_name}: {status}")
    print(f"   timings: " + ", ".join(f"{k}={v:.1f}s" for k, v in t.items()), flush=True)

solve("Base_PRT2", {"BASE"})
solve("PEP_PRT2", {"BASE", "COAL_PHASEOUT", "RE", "EV"})
print("ALL DONE")
