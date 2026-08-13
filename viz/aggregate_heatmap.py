"""Companion heatmap: the other macro aggregates, so the channel ledger can stay on Y alone.

The ledger prints one number per channel. This carries C, K, L, r and w for the same
experiments, as a tile grid -- the form that keeps every number legible on the page instead
of asking the reader to decode a colour ramp. Colour is a weak secondary cue; the number in
the tile is the data.

Diverging scale, symmetric about zero, on the same symmetric-log footing as the ledger's
axis: these aggregates span -0.559 to +0.276 with a cluster inside +/-0.05, so a linear ramp
renders two thirds of the grid as the same near-white tile.

Usage::

    python viz/aggregate_heatmap.py -o build/aggregate-heatmap.svg
"""
from __future__ import annotations

import argparse
import math
import os

from derive_channels import (DEFAULT_RUNS, baseline_lines, manifest, realized, realized_label,
                             steady_state)

INK, SUB, MUTE, GRID = "#222222", "#555555", "#888888", "#E6E6E6"
POLICY, SLATE = "#E3120B", "#7F8C8D"
SUPPLIED = {
    "ogcore build": "0.19.1 + PR#1189 + revert of PR#1184 (PSLmodels/OG-Core#1199), "
                    "local worktree integrate/v0191-plus-1189 @ e13c8f81",
    "OG-PHL": "calib/multi-industry-remittances @ ad9af7b",
}

COLS = ("Y", "C", "K", "L", "r", "w")
LINTHRESH = 0.01

# See channel_map.BUILD -- outputs go to the repo, not to the caller's cwd.
BUILD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build")

# Row order and grouping, so the grid reads as an argument rather than an alphabetical dump.
GROUPS = [
    ("the coupled run and its energy composite", ["coupled", "energy_full_real"]),
    ("the two candidate transmissions — alternatives, never summed",
     ["energy_cost_push_real", "energy_price_tfp_real"]),
    ("single channels at the real CLEWS price", ["energy_price", "clean_incidence", "carbon",
                                                 "energy_capex", "capital_intensity",
                                                 "investment", "health"]),
]

# Structural notes only. Anything with a MAGNITUDE in it is derived from the run manifest
# below -- a typed "46 deaths averted" is correct on v12 and wrong on v16, and survives the
# case change silently.
NOTES = {
    "energy_cost_push_real": "Option A′ — the reduced-form proxy the coupled run uses",
    "energy_price_tfp_real": "Option A — the structural alternative",
    "carbon": "carbon_tax binds here; the coupled run emits instead, so carbon binds nothing there",
    "investment": "~no grid-capex delta in this scenario",
    "energy_full_real": "equals coupled on Y/C/K/L/r at printed precision; w differs",
}

# Rows whose note should carry the run's realized magnitude instead of a typed one.
DERIVED_NOTE = {"health": "health", "coupled": "health"}


def ramp(v: float) -> tuple[str, str]:
    """Diverging fill + a legible text colour, on the ledger's symmetric-log footing."""
    if abs(v) < 0.0005:
        return "#FFFFFF", SLATE
    # 0.72 caps the saturation: at full strength the two big negatives read as a solid dark
    # block that pulls the eye off every other number on the grid.
    t = 0.72 * min(1.0, math.log10(1 + abs(v) / LINTHRESH) / math.log10(1 + 0.6 / LINTHRESH))
    # Blue for gains, red for losses -- the palette's gain/loss pair, lightened toward white.
    r0, g0, b0 = (0x21, 0x66, 0xAC) if v > 0 else (0xB2, 0x18, 0x2B)
    mix = lambda c: int(255 - (255 - c) * t)          # noqa: E731
    return f"#{mix(r0):02X}{mix(g0):02X}{mix(b0):02X}", ("#FFFFFF" if t > 0.55 else INK)


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render(results, man, out_path: str) -> None:
    moved = realized(man)
    W, ROW, CELL = 1520, 30, 78
    X_NAME, X_GRID = 34, 280
    s: list[str] = []

    def text(x, y, t, *, size=12, fill=INK, weight="normal", anchor="start", family=None, style="normal"):
        fam = family or "Inter, Helvetica Neue, Arial, sans-serif"
        s.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
                 f'text-anchor="{anchor}" font-family="{fam}" font-style="{style}">{esc(t)}</text>')

    mono = "SF Mono, Menlo, Consolas, monospace"
    s.append(f'<rect x="0" y="0" width="{W}" height="6" fill="#990F3D"/>')
    text(X_NAME, 44, "The other aggregates: consumption, capital, labour, the return, and wages",
         size=20, weight="700")
    text(X_NAME, 67, "Companion to the channel ledger, which carries Y. Steady state, % difference "
                     "reform vs baseline.", size=12.5, fill=SUB)
    y = 104
    for i, c in enumerate(COLS):
        text(X_GRID + i * CELL + CELL / 2, y, c, size=13, weight="700", anchor="middle")
    text(X_GRID + len(COLS) * CELL + 16, y, "note", size=11, fill=MUTE, weight="600")
    y += 10

    for title, names in GROUPS:
        y += 20
        s.append(f'<rect x="{X_NAME}" y="{y-11}" width="4" height="14" fill="{INK}"/>')
        text(X_NAME + 12, y, title, size=12, weight="700")
        y += 20
        for name in names:
            vals = results.get(name)
            if not vals:
                continue
            text(X_NAME, y + 19, name, size=12.5, family=mono, weight="600")
            for i, c in enumerate(COLS):
                v = vals.get(c)
                x = X_GRID + i * CELL
                if v is None:
                    continue
                fill, tcol = ramp(v)
                s.append(f'<rect x="{x+1}" y="{y+1}" width="{CELL-3}" height="{ROW-3}" rx="2" '
                         f'fill="{fill}" stroke="{GRID}" stroke-width="0.8"/>')
                lab = "0.000" if abs(v) < 0.0005 else f"{v:+.3f}"
                text(x + CELL / 2 - 1, y + 19, lab, size=11.5, family=mono, weight="700",
                     fill=tcol, anchor="middle")
            note = NOTES.get(name, "")
            if name in DERIVED_NOTE:
                got = realized_label(DERIVED_NOTE[name], moved.get(DERIVED_NOTE[name], {}))
                note = got or note
            if note:
                text(X_GRID + len(COLS) * CELL + 16, y + 19, note, size=10.5, fill=MUTE)
            y += ROW
    y += 26

    # legend: the ramp is secondary, so it gets one quiet strip
    text(X_NAME, y, "colour is a secondary cue on a symmetric-log scale — the number in the tile "
                    "is the data", size=10.5, fill=MUTE, style="italic")
    y += 22
    s.append(f'<line x1="{X_NAME}" y1="{y-10}" x2="{W-34}" y2="{y-10}" stroke="{GRID}" stroke-width="1"/>')
    text(X_NAME, y + 4, "BASELINE — derived from the run manifest, not retyped", size=11, weight="700")
    for i, line in enumerate(baseline_lines(man, SUPPLIED)):
        text(X_NAME, y + 20 + i * 14, line, size=10.5, fill=SUB if i < 1 else MUTE)
    y += 20 + len(baseline_lines(man, SUPPLIED)) * 14 + 20

    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{int(y)}" '
            f'viewBox="0 0 {W} {int(y)}"><rect width="{W}" height="{int(y)}" fill="#FFFFFF"/>')
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w") as fh:
        fh.write(head + "\n".join(s) + "</svg>")
    print(f"wrote {out_path}  ({W}x{int(y)})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-o", "--out", default=os.path.join(BUILD, "aggregate-heatmap.svg"))
    ap.add_argument("--runs", default=DEFAULT_RUNS)
    args = ap.parse_args()
    render(steady_state(args.runs), manifest(args.runs), args.out)


if __name__ == "__main__":
    main()
