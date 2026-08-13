"""Derive the channel table from source, never by hand.

Reads ``ogclews_link/channels.py`` with the AST (no import, so it needs no environment and
cannot pick up a shadowed build) and joins each channel to the steady-state result it
produced in a battery directory. Everything a channel figure prints comes from here.

Three things are derived rather than asserted:

* **Direction** -- ``og->clews`` channels carry the ``emit_`` prefix (the same rule the
  package's own CLI uses in ``cli.py``); everything else is ``clews->og``.
* **Receiving entry** -- the ``ctx (CouplingState): ...`` clause of each docstring names
  what the channel mutates or writes. ``og_reform`` is an OG-Core parameter object, so the
  channel binds the reform solve; ``clews_inputs`` is an artifact dict handed to a LATER
  CLEWS re-solve, so in a one-pass run it binds nothing.
* **One-pass binding status** -- follows from the receiving entry above, which is why it is
  not a per-channel literal that can drift out of date.

Usage::

    python viz/derive_channels.py                       # table to stdout
    python viz/derive_channels.py --json out.json       # machine-readable, for the figures
"""
from __future__ import annotations

import argparse
import ast
import csv
import json
import os
import re
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

# Defaults: channel definitions from this worktree (verified byte-identical to the branch
# that produced the battery); results from the v12 battery on the ieem worktree.
DEFAULT_CHANNELS = os.path.join(REPO, "ogclews_link", "channels.py")
DEFAULT_RUNS = os.path.expanduser("~/Projects/ogclews-link-ieem/ogclews_runs")

# The quantity each channel moves, with its unit. Sourced from the docstring maths and the
# parameter names, which state the transform but not a printable unit; kept here so a
# figure never prints a bare number. Keyed by channel name -- asserted complete against the
# parsed channel list at run time, so a new channel in source fails loudly instead of
# silently missing from a diagram.
QUANTITY = {
    "energy_price":        ("electricity levelized cost, reform/base", "ratio (1.0 = no change)"),
    "energy_price_tfp":    ("electricity levelized cost, reform/base", "ratio (1.0 = no change)"),
    "energy_cost_push":    ("electricity levelized cost, reform/base", "ratio (1.0 = no change)"),
    "investment":          ("power-grid (T&D) public capex",           "% of GDP"),
    "capital_intensity":   ("energy industry capital share",           "multiplier on gamma_m"),
    "energy_capex":        ("investment tax credit rate",              "rate (0-1)"),
    "carbon_tax":          ("carbon price",                            "USD per tCO2"),
    "emit_carbon_penalty": ("carbon price",                            "USD per tCO2"),
    "emit_discount_rate":  ("OG equilibrium return r_p",               "rate per year"),
    "emit_energy_demand":  ("OG sectoral activity Y_m, reform/base",   "ratio (1.0 = no change)"),
    "health":              ("PM2.5-attributable mortality",            "deaths per year"),
}

# Channels that are two implementations of ONE economic idea -- the price of electricity
# reaching production. They are alternatives, never summed. Derived-adjacent: the docstrings
# label them "Option A" / "Option A'" explicitly, and the label is asserted below.
TRANSMISSION_OPTIONS = {"energy_price_tfp": "A", "energy_cost_push": "A'"}


def _ctx_clause(doc: str) -> str:
    """The ``ctx (CouplingState): ...`` line -- what the channel reads, mutates or writes."""
    m = re.search(r"ctx \(CouplingState\):\s*(.+?)(?:\n\s*\n|\n\s+\w+ \(|\n\s+Returns:)", doc, re.S)
    if not m:
        return ""
    return re.sub(r"\s+", " ", m.group(1).replace("``", "")).strip().rstrip(".")


def _summary(doc: str) -> str:
    """First docstring line, with the trailing ``(direction)`` parenthetical removed."""
    first = doc.strip().split("\n")[0].strip()
    return re.sub(r"\s*\((?:clews->og|og->clews)[^)]*\)\s*\.?$", "", first).rstrip(".")


def parse_channels(path: str = DEFAULT_CHANNELS) -> list[dict]:
    """Every public channel in ``channels.py``, in source order, with derived metadata."""
    with open(path) as fh:
        tree = ast.parse(fh.read(), filename=path)

    out = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name.startswith("_"):
            continue
        doc = ast.get_docstring(node) or ""
        if not doc:
            continue

        emit = node.name.startswith("emit_")
        clause = _ctx_clause(doc)

        # Receiving entry -> binding status. og_reform is mutated before the reform solve,
        # so it binds; clews_inputs is an artifact for a later CLEWS re-solve, so a one-pass
        # run never reads it back.
        writes_og = "og_reform" in clause or "mutates the energy industry" in clause
        writes_clews = "clews_inputs" in clause
        if writes_clews and not writes_og:
            receives, binds, why = "CLEWS input artifact", False, "emitted for a later CLEWS re-solve"
        elif writes_og:
            receives, binds, why = "OG-Core reform parameters", True, "mutates the reform before it solves"
        else:
            receives, binds, why = "(unresolved)", None, "docstring names no ctx target"

        quantity, unit = QUANTITY.get(node.name, ("(unmapped)", "(unmapped)"))
        out.append({
            "name": node.name,
            "direction": "og->clews" if emit else "clews->og",
            "summary": _summary(doc),
            "ctx_clause": clause,
            "receives": receives,
            "binds_one_pass": binds,
            "binding_note": why,
            "quantity": quantity,
            "unit": unit,
            "option": TRANSMISSION_OPTIONS.get(node.name),
            "lineno": node.lineno,
        })

    # Fail loudly if source grew a channel this table does not describe.
    unmapped = [c["name"] for c in out if c["quantity"] == "(unmapped)"]
    if unmapped:
        raise SystemExit(f"channels.py defines channels with no QUANTITY entry: {unmapped}. "
                         "Add them (with a unit) before rendering any figure.")
    # And confirm the Option A / A' labels still exist in the docstrings we read them from.
    for name, opt in TRANSMISSION_OPTIONS.items():
        doc_has = any(c["name"] == name and re.search(rf"Option {re.escape(opt)}(?![\w'])", c["summary"] + c["ctx_clause"])
                      for c in out)
        src = open(path).read()
        if not doc_has and f"Option {opt}" not in src:
            raise SystemExit(f"{name}: docstring no longer labels it 'Option {opt}'.")
    return out


def steady_state(runs_dir: str = DEFAULT_RUNS) -> dict[str, dict[str, float]]:
    """The ``SS`` row of every ``macro_table.csv`` under ``runs_dir``.

    Values are percent differences, reform vs baseline (``report.macro_pct_diff``: the
    reform-minus-base gap over base, times 100). The unit is percent -- print it.
    """
    out = {}
    if not os.path.isdir(runs_dir):
        return out
    for name in sorted(os.listdir(runs_dir)):
        path = os.path.join(runs_dir, name, "macro_table.csv")
        if not os.path.isfile(path):
            continue
        with open(path) as fh:
            rows = list(csv.DictReader(fh))
        ss = next((r for r in rows if (r.get("Year") or "").strip() == "SS"), None)
        if ss:
            out[name] = {k: float(v) for k, v in ss.items()
                         if k != "Year" and v not in (None, "")}
    return out


def manifest(runs_dir: str = DEFAULT_RUNS, experiment: str = "coupled") -> dict:
    """One run's ``ogclews_manifest.json`` -- what the run ACTUALLY applied, on what stack."""
    path = os.path.join(runs_dir, experiment, "ogclews_manifest.json")
    if not os.path.isfile(path):
        return {}
    with open(path) as fh:
        return json.load(fh)


def applied_channels(man: dict) -> set[str]:
    """The channels a run applied, from its own manifest.

    Authoritative, and the reason no figure should keep its own copy of this list: the
    coupled run applies ``emit_carbon_penalty`` and NOT ``carbon_tax``, which is the single
    easiest thing to get wrong about it.
    """
    return {c["id"] for c in man.get("channels", []) if "id" in c}


def realized(man: dict) -> dict[str, dict]:
    """Per-channel provenance: the magnitude each channel actually moved, keyed by channel."""
    return {p["channel"]: p for p in man.get("provenance", []) if "channel" in p}


def realized_label(name: str, prov: dict) -> str:
    """How much this channel ACTUALLY moved on this run, from the manifest's provenance.

    Derived rather than written down, because the magnitudes move between cases and a figure
    that carries them as literals goes quietly wrong: the health channel is 46 deaths
    averted on v12 and 253 on v16, so a hand-typed "46" survives the case change and lies.
    """
    if not prov:
        return ""
    g = prov.get
    if name == "health":
        d = g("mortality_excess_deaths")
        if d is None:
            return ""
        return (f"{abs(d):.0f} deaths {'averted' if d < 0 else 'added'}/yr  ·  "
                f"PM2.5 {g('emissions_change', 0) * 100:+.2f}%  ·  dose-response M={g('dose_response_M', '?')}")
    if name == "investment":
        return f"{g('cumulative_pct_gdp', 0) * 100:.4f}% of GDP cumulative, via {g('target', '?')}"
    if name == "energy_price":
        return (f"consumption wedge {g('dtau_mean', 0) * 100:+.2f}pp mean  ·  "
                f"revenue recycled {g('recycled_pct_gdp', 0) * 100:.4f}% of GDP")
    if name == "energy_cost_push":
        return (f"max unit-cost haircut {g('max_haircut_0', 0) * 100:.4f}%  ·  "
                f"{g('n_industries_hit', '?')} industries hit")
    if name == "emit_carbon_penalty":
        return f"${g('carbon_price_mean', 0):.0f}/tCO2 written  ·  species present in export: {g('species_in_export')}"
    if name == "emit_discount_rate":
        return f"DiscountRate {g('clews_discount_rate', 0) * 100:.2f}%  ·  from {g('og_rate_series', '?')}"
    if name == "emit_energy_demand":
        return f"demand scaled x{g('mean_ratio', 0):.4f} mean  ·  from {g('og_activity', '?')}"
    # Fallback: the first float that is not a flag, so a new channel still shows something.
    for k, v in prov.items():
        if isinstance(v, float):
            return f"{k} = {v:.6g}"
    return ""


def baseline_lines(man: dict, supplied: dict[str, str] | None = None) -> list[str]:
    """The on-figure baseline caption, derived from the manifest rather than retyped.

    Some fields are NOT derivable and must be passed in ``supplied``: the ogcore build (the
    link runs in an environment with no ogcore, so no run artifact records it -- and a
    version string would not identify a build anyway, since two local builds both report
    0.19.1) and the country repo's branch/commit. They are printed under a SUPPLIED label so
    the figure never implies provenance it does not have.
    """
    if not man:
        return ["(no run manifest found -- baseline unverified)"]
    og = man.get("og_model", {})
    sc = man.get("scenario", {})
    # Strip the known "{repo}-{version}-" prefix exactly; splitting on "-" would truncate
    # any calibration name that itself contains one.
    stem = os.path.basename(man.get("baseline_dir", ""))
    prefix = f"{og.get('repo', '')}-{og.get('version', '')}-"
    calib = stem[len(prefix):] if stem.startswith(prefix) else (stem or "?")
    price = next((p for p in man.get("provenance", [])
                  if p.get("channel") == "energy_price_source"), {})
    lines = [
        f"CLEWs {man.get('clews_run', '?')}  ·  scenario {sc.get('name', '?')}  ·  "
        f"OG {og.get('repo', '?')} {og.get('package', '?')} {og.get('version', '?')}  ·  calibration {calib}",
        f"Run {man.get('timestamp', '?')}  ·  experiment {man.get('experiment', {}).get('name', '?')}  ·  "
        f"channels applied: {', '.join(sorted(applied_channels(man))) or '?'}",
    ]
    if price:
        lines.append(
            f"Electricity price signal: kind={price.get('kind', '?')} from {price.get('base', '?')} "
            f"at busbar {price.get('busbar', '?')} — a LEVELIZED COST, not a dual.")
    sup = "  ·  ".join(f"{k} {v}" for k, v in (supplied or {}).items()) or "(none given)"
    lines.append(f"SUPPLIED, not derived — {sup}. No run artifact records these, and a version string "
                 "would not identify a build in any case.")
    return lines


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--channels", default=DEFAULT_CHANNELS)
    ap.add_argument("--runs", default=DEFAULT_RUNS)
    ap.add_argument("--json", default=None, help="write the derived table here")
    args = ap.parse_args()

    channels = parse_channels(args.channels)
    results = steady_state(args.runs)

    print(f"channels.py: {args.channels}")
    print(f"results:     {args.runs}  ({len(results)} experiments with an SS row)\n")

    for d in ("clews->og", "og->clews"):
        print(f"=== {d} " + "=" * 58)
        for c in channels:
            if c["direction"] != d:
                continue
            bind = {True: "BINDS", False: "emit-only (binds nothing in one pass)",
                    None: "?"}[c["binds_one_pass"]]
            opt = f"  [Option {c['option']}]" if c["option"] else ""
            print(f"\n  {c['name']}{opt}")
            print(f"    moves     : {c['quantity']}  [{c['unit']}]")
            print(f"    into      : {c['receives']} -- {bind}")
            for line in textwrap.wrap(c["ctx_clause"], 84):
                print(f"    ctx       : {line}")
        print()

    print("=== steady-state Y, % vs baseline " + "=" * 40)
    for name, vals in sorted(results.items(), key=lambda kv: kv[1].get("Y", 0.0)):
        print(f"  {name:24} Y {vals.get('Y', float('nan')):+7.3f}   "
              + "  ".join(f"{k} {vals[k]:+6.3f}" for k in ("C", "K", "L", "r", "w") if k in vals))

    if args.json:
        with open(args.json, "w") as fh:
            json.dump({"channels": channels, "steady_state": results,
                       "channels_source": os.path.abspath(args.channels),
                       "runs_source": os.path.abspath(args.runs)}, fh, indent=2)
        print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()
