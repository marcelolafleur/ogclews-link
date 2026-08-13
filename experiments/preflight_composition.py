#!/usr/bin/env python3
"""Static composition linter for MUIO/OSeMOSYS cases — no solve, milliseconds.

Motivation (2026-08-13): the v18 PEP composition shipped infeasible — a UDC
EQUALITY (NUCLEAR_CAPACITY_TARGET: 1.2 GW by 2032) collided with envelopes under
which zero nuclear is buildable before 2035. CBC burned 2 h with no verdict. This
linter catches that class of defect by static arithmetic on the case JSONs.

Checks:
  A. UDC attainability: for each constraint (Tag=1 equality, Tag=0 inequality),
     for each year with an explicit merged RHS (UCC), compute the attainable LHS
     interval from members' merged capacity bounds (RC, TAMaxCI/TAMinCI cumulative,
     TAMaxC/TAMinC) x CCM/CNCM multipliers. Flag RHS outside the interval
     (equality) or provably unreachable (inequality). Constraint-years with any
     nonzero CAM (activity multiplier) are reported as SKIPPED (not provable
     statically).
  B. TAL > TAU crossings post-merge (activity lower bound above upper bound).
  C. AEL emission caps with no EAR coverage (cap binds nothing — likely a
     modeling mistake, warning only).

Merge semantics (verified by the coordinating session against generated
data_processed.txt, 2026-08-13): layers = SC_0 then active scenarios in
genData["osy-scenarios"] order; an explicit numeric value in a later layer
OVERRIDES, None/missing INHERITS. Values >= 9999 are open-bound sentinels.
Conservative rule: the lower capacity bound ignores forced TAMinCI builds
(retirement timing unknown here), so every "provably infeasible" flag is a real
impossibility; there are no false positives from retirement arithmetic.

Usage:
  python3 preflight_composition.py <case_dir> <SCENARIO_NAME> [SCENARIO_NAME ...]
Exit: 2 = provable infeasibility found; 1 = warnings only; 0 = clean.
"""
import json, sys
from pathlib import Path

SENTINEL = 9999           # >= this: treat as unbounded
INF = float("inf")


def year_items(row):
    return {k: v for k, v in row.items() if k.isdigit() and isinstance(v, (int, float))}


def merged(param_map, active_scenario_ids):
    """Coordinator-verified layer merge: SC_0 first, explicit overrides, None inherits."""
    order = ["SC_0"] + [s for s in active_scenario_ids if s != "SC_0"]
    out = {}
    for sc in order:
        for r in param_map.get(sc) or []:
            key = (r.get("TechId"), r.get("MoId"), r.get("EmisId"), r.get("ConId"))
            tgt = out.setdefault(key, {})
            for k, v in r.items():
                if k.isdigit() and isinstance(v, (int, float)):
                    tgt[k] = v
    return out


def by_tech(m):
    """Collapse merged() keys to TechId (for params keyed by tech only)."""
    out = {}
    for (tech, _mo, _emis, _con), years in m.items():
        out.setdefault(tech, {}).update(years)
    return out


def by_con_tech(m):
    out = {}
    for (tech, _mo, _emis, con), years in m.items():
        out[(con, tech)] = years
    return out


def load_case(case_dir, scenario_names):
    d = Path(case_dir)
    g = json.load(open(d / "genData.json"))
    name2id = {s["Scenario"]: s["ScenarioId"] for s in g["osy-scenarios"]}
    unknown = [n for n in scenario_names if n not in name2id]
    if unknown:
        raise SystemExit(f"unknown scenario(s) {unknown}; case has {list(name2id)}")
    # preserve genData order among the active ones
    active = [s["ScenarioId"] for s in g["osy-scenarios"] if s["Scenario"] in scenario_names]
    tech_name = {t["TechId"]: t["Tech"] for t in g.get("osy-tech") or []}
    years = [str(y) for y in (g.get("osy-years") or [])] or None
    ryt = json.load(open(d / "RYT.json"))
    rytcn = json.load(open(d / "RYTCn.json"))
    rycn = json.load(open(d / "RYCn.json"))
    rye = json.load(open(d / "RYE.json")) if (d / "RYE.json").exists() else {}
    rytem = json.load(open(d / "RYTEM.json")) if (d / "RYTEM.json").exists() else {}
    return g, active, tech_name, ryt, rytcn, rycn, rye, rytem


def cap_bounds(tech, y, years_sorted, rc, tamaxci, taminci, tamaxc, taminc):
    """Attainable [total capacity lo, hi] and [new capacity lo, hi] for tech in year y."""
    def val(m, yy, default):
        v = (m.get(tech) or {}).get(yy)
        return default if v is None else v
    resid = val(rc, y, 0.0)
    hi = resid
    for yy in years_sorted:
        if int(yy) > int(y):
            break
        mx = val(tamaxci, yy, INF)
        if mx >= SENTINEL:
            hi = INF
            break
        hi += mx
    tmaxc = val(tamaxc, y, INF)
    if tmaxc < SENTINEL:
        hi = min(hi, tmaxc)
    lo = max(resid, val(taminc, y, 0.0))
    n_lo = val(taminci, y, 0.0)
    n_hi = val(tamaxci, y, INF)
    if n_hi >= SENTINEL:
        n_hi = INF
    return lo, hi, n_lo, n_hi


def main(case_dir, scenario_names):
    g, active, tech_name, ryt, rytcn, rycn, rye, rytem = load_case(case_dir, scenario_names)
    tn = lambda t: tech_name.get(t, t)
    rc = by_tech(merged(ryt.get("RC") or {}, active))
    tamaxci = by_tech(merged(ryt.get("TAMaxCI") or {}, active))
    taminci = by_tech(merged(ryt.get("TAMinCI") or {}, active))
    tamaxc = by_tech(merged(ryt.get("TAMaxC") or {}, active))
    taminc = by_tech(merged(ryt.get("TAMinC") or {}, active))
    tau = by_tech(merged(ryt.get("TAU") or {}, active))
    tal = by_tech(merged(ryt.get("TAL") or {}, active))
    ccm = by_con_tech(merged(rytcn.get("CCM") or {}, active))
    cncm = by_con_tech(merged(rytcn.get("CNCM") or {}, active))
    cam = by_con_tech(merged(rytcn.get("CAM") or {}, active))
    ucc = {}
    for (_t, _m, _e, con), yrs in merged(rycn.get("UCC") or {}, active).items():
        ucc.setdefault(con, {}).update(yrs)

    all_years = sorted({y for m in (rc, tamaxci) for t in m for y in m[t]}, key=int)
    errors, warnings, skipped = [], [], []

    # --- A: UDC attainability ---
    for con in g.get("osy-constraints") or []:
        cid, cname, tag = con.get("ConId"), con.get("Con"), con.get("Tag")
        members = con.get("CM") or []
        rhs_years = ucc.get(cid) or {}
        for y, rhs in sorted(rhs_years.items(), key=lambda kv: int(kv[0])):
            act_dep = [t for t in members
                       if any(abs(v) > 1e-12 for v in ((cam.get((cid, t)) or {}).get(y),) if v is not None)]
            if act_dep:
                skipped.append(f"{cname} [{y}]: activity-dependent (CAM on "
                               f"{', '.join(tn(t) for t in act_dep[:3])}) — not statically provable")
                continue
            lo = hi = 0.0
            detail = []
            for t in members:
                c_cap = (ccm.get((cid, t)) or {}).get(y) or 0.0
                c_new = (cncm.get((cid, t)) or {}).get(y) or 0.0
                if c_cap == 0.0 and c_new == 0.0:
                    continue
                tlo, thi, nlo, nhi = cap_bounds(t, y, all_years, rc, tamaxci, taminci, tamaxc, taminc)
                for coef, blo, bhi in ((c_cap, tlo, thi), (c_new, nlo, nhi)):
                    if coef == 0.0:
                        continue
                    a, b = coef * blo, coef * bhi
                    lo += min(a, b)
                    hi += max(a, b)
                detail.append(f"{tn(t)}: cap∈[{tlo:g},{thi:g}] × {c_cap:g}")
            eps = 1e-6 * max(1.0, abs(rhs))
            if tag == 1 and (rhs < lo - eps or rhs > hi + eps):
                errors.append(f"EQUALITY UNATTAINABLE: {cname} [{y}] requires {rhs:g}, "
                              f"attainable LHS ∈ [{lo:g}, {hi:g}]  ({'; '.join(detail)})")
            elif tag == 0 and lo > rhs + eps:
                errors.append(f"INEQUALITY UNSATISFIABLE: {cname} [{y}] requires LHS ≤ {rhs:g}, "
                              f"minimum attainable LHS = {lo:g}  ({'; '.join(detail)})")

        # Path check (equalities, capacity-multiplier constraints). A UDC2 row only
        # binds in years where a multiplier or the RHS is nonzero; rows with all-zero
        # multipliers and zero RHS are vacuous (0=0) and pin NOTHING — anchoring on
        # them produces false positives (learned on the v18 nuclear case, where the
        # early 2021-25 build window is open and non-target years are vacuous).
        # Between consecutive BINDING years y0 -> y1 with a uniform capacity
        # coefficient c, the equality pins member capacity S at both ends
        # (S = RHS/c); no early retirement exists in OSeMOSYS, so
        # S(y1) <= S(y0) + total buildable in (y0, y1]. S above that is provably
        # unreachable. (Natural vintage retirement could lower S; that direction is
        # not provable statically and stays unflagged.)
        if tag != 1:
            continue
        binding = []
        vac_bad = False
        for y, rhs in sorted(rhs_years.items(), key=lambda kv: int(kv[0])):
            coefs = {t: (ccm.get((cid, t)) or {}).get(y) or 0.0 for t in members}
            nz = {t: c for t, c in coefs.items() if c != 0.0}
            has_other = any(((cncm.get((cid, t)) or {}).get(y) or (cam.get((cid, t)) or {}).get(y))
                            for t in members)
            if not nz and not has_other:
                if abs(rhs) > 1e-12:
                    errors.append(f"VACUOUS ROW WITH NONZERO RHS: {cname} [{y}] demands "
                                  f"{rhs:g} but every member multiplier is zero — 0 = {rhs:g}")
                    vac_bad = True
                continue
            if has_other:
                binding.append(None)      # non-capacity terms: break the chain, stay honest
                continue
            uniq = set(nz.values())
            binding.append((y, rhs, nz, uniq.pop() if len(uniq) == 1 else None))
        chain = [b for b in binding if b is not None]
        for (y0, r0, nz0, c0), (y1, r1, nz1, c1) in zip(chain, chain[1:]):
            if c0 is None or c1 is None or c0 != c1 or set(nz0) != set(nz1):
                continue  # mixed coefficients: static check already ran; skip path claim
            s0, s1 = r0 / c0, r1 / c1
            buildable = 0.0
            for t in nz1:
                for yy in all_years:
                    if int(y0) < int(yy) <= int(y1):
                        v = (tamaxci.get(t) or {}).get(yy)
                        v = INF if v is None or v >= SENTINEL else v
                        buildable += v
                if buildable == INF:
                    break
            eps = 1e-6 * max(1.0, abs(s0), abs(s1))
            if s1 > s0 + buildable + eps:
                errors.append(
                    f"EQUALITY PATH UNREACHABLE: {cname} pins member capacity to {s0:g} in "
                    f"{y0} and demands {s1:g} in {y1}, but only {buildable:g} is buildable "
                    f"in ({y0},{y1}] (TAMaxCI) — max attainable {s0 + buildable:g}")

    # --- B: TAL > TAU crossings ---
    for t in sorted(set(tal) & set(tau)):
        for y in sorted(set(tal[t]) & set(tau[t]), key=int):
            lo_, hi_ = tal[t][y], tau[t][y]
            if hi_ >= SENTINEL:
                continue
            if lo_ > hi_ + 1e-9:
                errors.append(f"TAL>TAU: {tn(t)} [{y}] activity lower bound {lo_:g} "
                              f"exceeds upper bound {hi_:g}")

    # --- C: AEL caps without EAR coverage ---
    ael = {}
    for (_t, _m, emis, _c), yrs in merged(rye.get("AEL") or {}, active).items():
        ael.setdefault(emis, {}).update(yrs)
    covered = set()
    for (_t, _m, emis, _c), yrs in merged(rytem.get("EAR") or {}, active).items():
        if any(abs(v) > 1e-12 for v in yrs.values()):
            covered.add(emis)
    for emis, yrs in ael.items():
        live = [y for y, v in yrs.items() if v < SENTINEL]
        if live and emis not in covered:
            warnings.append(f"EMISSION CAP WITHOUT COVERAGE: {emis} has AEL in "
                            f"{len(live)} year(s) but no tech has a nonzero EAR for it")

    comp = "+".join(scenario_names)
    print(f"preflight_composition: {Path(case_dir).name} [{comp}] — "
          f"{len(errors)} error(s), {len(warnings)} warning(s), {len(skipped)} skipped")
    for e in errors:
        print(f"  ERROR   {e}")
    for w in warnings:
        print(f"  WARNING {w}")
    for s in skipped:
        print(f"  skipped {s}")
    return 2 if errors else (1 if warnings else 0)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2:]))
