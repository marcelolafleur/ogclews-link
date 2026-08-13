#!/usr/bin/env python3
"""Apply/undo the coupling-loop perturbations to Philippines_v18_SOLVBENCH.

The three knobs mirror the og->clews emitters:
  dr <value>          emit_discount_rate  -> R.json DR (base scenario SC_0)
  demand <factor>     emit_energy_demand  -> RYC.json SAD, all nonzero year-values scaled
  carbon <value>      emit_carbon_penalty -> RYE.json EP, all emissions, all years
  reset               restore every touched file from its .solvbench-orig backup

Backups: first touch of a file copies it to <name>.solvbench-orig (inside SOLVBENCH
only). reset copies them back. Never touches any other case.
"""
import json, shutil, sys
from pathlib import Path

CASE_DIR = Path("/Users/marcelolafleur/muiogoai/MUIOGO/WebAPP/DataStorage/Philippines_v18_SOLVBENCH")
BASE_SCENARIO = "SC_0"


def load(name):
    p = CASE_DIR / name
    orig = CASE_DIR / (name + ".solvbench-orig")
    if not orig.exists():
        shutil.copy2(p, orig)
    return p, json.load(open(p))


def save(p, d):
    json.dump(d, open(p, "w"), indent=4)
    print(f"wrote {p.name}")


def year_keys(row):
    return [k for k in row if k.isdigit()]


def set_dr(value):
    p, d = load("R.json")
    old = d["DR"][BASE_SCENARIO][0]["value"]
    d["DR"][BASE_SCENARIO][0]["value"] = value
    save(p, d)
    print(f"DR {old} -> {value}")


def scale_demand(factor):
    p, d = load("RYC.json")
    n = 0
    for row in d["SAD"].get(BASE_SCENARIO) or []:
        for y in year_keys(row):
            if row[y]:
                row[y] = row[y] * factor
                n += 1
    save(p, d)
    print(f"SAD: scaled {n} nonzero year-values by {factor}")
    if n == 0:
        raise SystemExit("scaled nothing — SAD may live in a different scenario")


def set_carbon(value):
    p, d = load("RYE.json")
    n = 0
    for row in d["EP"].get(BASE_SCENARIO) or []:
        for y in year_keys(row):
            row[y] = value
            n += 1
    save(p, d)
    print(f"EP: set {n} year-values to {value}")


def reset():
    n = 0
    for orig in CASE_DIR.glob("*.solvbench-orig"):
        target = CASE_DIR / orig.name.replace(".solvbench-orig", "")
        shutil.copy2(orig, target)
        print(f"restored {target.name}")
        n += 1
    print(f"reset: {n} file(s)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    cmd = sys.argv[1]
    if cmd == "dr":
        set_dr(float(sys.argv[2]))
    elif cmd == "demand":
        scale_demand(float(sys.argv[2]))
    elif cmd == "carbon":
        set_carbon(float(sys.argv[2]))
    elif cmd == "reset":
        reset()
    else:
        raise SystemExit(__doc__)
