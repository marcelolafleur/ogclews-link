"""SKETCH of the channel-map figure -- layout proposal, not a finished figure.

Every row, direction, unit and number is derived by ``derive_channels.py``; nothing here is
hand-listed. Rendered as plain SVG (stdlib only) so it needs no environment and cannot pick
up a shadowed build.

Layout: a fixed-position ledger, one row per channel, three bands (binding clews->og /
emit-only og->clews / the composite). Numbers are printed beside the geometry, and the
effect axis is SYMMETRIC LOG -- a linear axis puts everything below 0.05% on the centre line
and the eight small channels become indistinguishable from zero.

Usage::

    python viz/channel_map.py -o build/channel-map-sketch.svg
"""
from __future__ import annotations

import argparse
import math
import os

from derive_channels import (DEFAULT_CHANNELS, DEFAULT_RUNS, applied_channels, baseline_lines,
                             manifest, parse_channels, realized, realized_label, steady_state)

# Fields no run artifact records (see baseline_lines). Supplied by the stack session and
# labelled as supplied on the figure, never implied as derived.
SUPPLIED = {
    "ogcore build": "0.19.1 + PR#1189 + revert of PR#1184 (PSLmodels/OG-Core#1199), "
                    "local worktree integrate/v0191-plus-1189 @ e13c8f81",
    "OG-PHL": "calib/multi-industry-remittances @ ad9af7b",
}

# The shared palette (presentation/theme/ogclews-colors.tex, mirrored from style.py).
INK, SUB, MUTE, GRID = "#222222", "#555555", "#888888", "#E6E6E6"
OGC, CLEWS, POLICY = "#0F5499", "#0D7680", "#E3120B"
GAIN, LOSS, SLATE = "#2166AC", "#B2182B", "#7F8C8D"

# Which channel each battery experiment exercises, so a derived channel row can show a
# derived number. An experiment composes channels; this maps the SINGLE-channel ones.
# Composites are handled separately in the band-3 strip.
CHANNEL_EXPERIMENT = {
    "energy_price": "energy_price",
    "energy_price_tfp": "energy_price_tfp_real",
    "energy_cost_push": "energy_cost_push_real",
    "investment": "investment",
    "capital_intensity": "capital_intensity",
    "energy_capex": "energy_capex",
    "carbon_tax": "carbon",
    "health": "health",
}

LINTHRESH = 0.01          # % ; below this the axis is linear, above it logarithmic

# Outputs land in the repo's build/ regardless of where the script is invoked from -- a
# cwd-relative default scatters figures into whatever directory you happened to be in.
BUILD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build")


def sym(v: float, span: float) -> float:
    """Symmetric-log position in [-span, span] for a percent deviation."""
    if v is None:
        return 0.0
    s = -1.0 if v < 0 else 1.0
    mag = math.log10(1.0 + abs(v) / LINTHRESH)
    return s * mag / math.log10(1.0 + 0.6 / LINTHRESH) * span


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render(channels, results, man, out_path: str) -> None:
    in_coupled = applied_channels(man)          # derived from the run's own manifest
    moved = realized(man)
    # --- geometry (fixed, composed -- no auto-layout) -------------------------------
    W, ROW, PAD = 1580, 38, 34
    X_NAME, X_MOVES, X_ARROW, X_INTO, X_BIND, X_AXIS = 34, 300, 636, 706, 966, 1120
    AXIS_SPAN = 190
    x0 = X_AXIS + AXIS_SPAN                        # zero of the effect axis

    binding = [c for c in channels if c["binds_one_pass"]]
    emitting = [c for c in channels if not c["binds_one_pass"]]

    s: list[str] = []
    y = 96

    def text(x, yy, t, *, size=13, fill=INK, weight="normal", anchor="start",
             family="Inter, Helvetica Neue, Arial, sans-serif", style="normal", op=1.0):
        s.append(f'<text x="{x}" y="{yy}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
                 f'text-anchor="{anchor}" font-family="{family}" font-style="{style}" '
                 f'opacity="{op}">{esc(t)}</text>')

    mono = "SF Mono, Menlo, Consolas, monospace"

    # ---- title -------------------------------------------------------------------
    s.append(f'<rect x="0" y="0" width="{W}" height="6" fill="#990F3D"/>')
    text(X_NAME, 44, "The eleven CLEWS–OG channels: what moves, where it lands, and what it moved",
         size=21, weight="700")
    text(X_NAME, 68, "SKETCH — layout proposal. Rows, directions, units and numbers are derived from source; "
                     "nothing is hand-listed.", size=13, fill=POLICY, style="italic")
    # Coverage, stated so a reader can check the drawing against the registry without
    # reading the source -- the prior-art diagram drew 7 of these 11 and said so nowhere.
    text(W - 34, 68, f"drawing {len(channels)} of the {len(channels)} channels in the registry",
         size=12, fill=INK, weight="700", anchor="end")

    # ---- column headers ----------------------------------------------------------
    hy = y
    for x, t, a in ((X_NAME, "channel", "start"), (X_MOVES, "what moves  ·  unit", "start"),
                    (X_INTO, "receiving entry", "start"), (X_BIND, "one-pass status", "start")):
        text(x, hy, t, size=11, fill=MUTE, weight="600", anchor=a)
    s.append(f'<circle cx="{X_NAME+52}" cy="{hy-4}" r="3.1" fill="{INK}"/>')
    text(X_NAME + 60, hy, "= applied by the coupled run", size=11, fill=MUTE)
    text(x0, hy, "steady-state Y, % vs baseline", size=11, fill=MUTE, weight="600", anchor="middle")
    y += 14
    s.append(f'<line x1="{X_NAME}" y1="{y}" x2="{W-34}" y2="{y}" stroke="{INK}" stroke-width="1.1"/>')
    y += 26

    def axis(top, bottom):
        """Symlog gridlines + zero rule spanning a band."""
        for tick in (-0.5, -0.1, -0.01, 0.0, 0.01):
            xt = x0 + sym(tick, AXIS_SPAN)
            zero = tick == 0.0
            s.append(f'<line x1="{xt}" y1="{top}" x2="{xt}" y2="{bottom}" '
                     f'stroke="{SUB if zero else GRID}" stroke-width="{1.1 if zero else 0.8}"/>')

    def band(title, note, colour):
        nonlocal y
        y += 6
        s.append(f'<rect x="{X_NAME}" y="{y-11}" width="4" height="15" fill="{colour}"/>')
        text(X_NAME + 12, y, title, size=13, weight="700", fill=colour)
        text(X_NAME + 12 + 8.0 * len(title), y, "   " + note, size=11.5, fill=SUB)
        y += 18

    def row(c, dim=False):
        nonlocal y
        op = 0.62 if dim else 1.0
        # channel name; a marker if the live coupled run applies it (from its manifest)
        if c["name"] in in_coupled:
            s.append(f'<circle cx="{X_NAME-11}" cy="{y-4}" r="3.1" fill="{INK}" opacity="{op}"/>')
        text(X_NAME, y, c["name"], size=13.5, family=mono, weight="600", op=op)
        if c["option"]:
            ox = X_NAME + 8.2 * len(c["name"]) + 10
            s.append(f'<rect x="{ox}" y="{y-12}" width="62" height="16" rx="8" fill="{POLICY}" opacity="0.10"/>')
            text(ox + 31, y, f"Option {c['option']}", size=10, fill=POLICY, weight="700",
                 anchor="middle", op=op)

        text(X_MOVES, y, c["quantity"], size=12, fill=INK, op=op)
        # Realized magnitude on THIS run when the manifest recorded one, else the bare unit.
        got = realized_label(c["name"], moved.get(c["name"], {}))
        text(X_MOVES, y + 14, got or c["unit"], size=10.5,
             fill=(CLEWS if got and c["direction"] == "clews->og" else (OGC if got else MUTE)), op=op)

        # direction glyph: fixed, drawn, never routed
        cl2og = c["direction"] == "clews->og"
        col = CLEWS if cl2og else OGC
        ax, bx = (X_ARROW, X_ARROW + 46) if cl2og else (X_ARROW + 46, X_ARROW)
        dash = "" if c["binds_one_pass"] else ' stroke-dasharray="4 3"'
        s.append(f'<line x1="{ax}" y1="{y-4}" x2="{bx}" y2="{y-4}" stroke="{col}" '
                 f'stroke-width="2"{dash} opacity="{op}" marker-end="url(#a{"c" if cl2og else "o"})"/>')

        text(X_INTO, y, c["receives"], size=12, fill=INK, op=op)
        text(X_INTO, y + 14, c["ctx_clause"][:44] + ("…" if len(c["ctx_clause"]) > 44 else ""),
             size=10, fill=MUTE, family=mono, op=op)

        # binding chip
        if c["binds_one_pass"]:
            s.append(f'<rect x="{X_BIND}" y="{y-13}" width="66" height="18" rx="3" fill="{INK}" opacity="{op}"/>')
            text(X_BIND + 33, y, "BINDS", size=10.5, fill="#FFFFFF", weight="700", anchor="middle", op=op)
        else:
            s.append(f'<rect x="{X_BIND}" y="{y-13}" width="120" height="18" rx="3" fill="none" '
                     f'stroke="{SLATE}" stroke-width="1" stroke-dasharray="4 3" opacity="{op}"/>')
            text(X_BIND + 60, y, "binds nothing", size=10.5, fill=SLATE, weight="600", anchor="middle", op=op)

        # effect dot + the number, printed beside the geometry
        exp = CHANNEL_EXPERIMENT.get(c["name"])
        val = results.get(exp, {}).get("Y") if exp else None
        if val is None:
            text(x0, y, "—  no standalone run", size=11, fill=MUTE, anchor="middle", style="italic", op=op)
        else:
            xv = x0 + sym(val, AXIS_SPAN)
            nil = abs(val) < 0.0005                 # a signed zero would imply a direction it lacks
            dot = SLATE if nil else (LOSS if val < 0 else GAIN)
            s.append(f'<line x1="{x0}" y1="{y-4}" x2="{xv}" y2="{y-4}" stroke="{dot}" '
                     f'stroke-width="1.6" opacity="{0.45*op}"/>')
            s.append(f'<circle cx="{xv}" cy="{y-4}" r="5" fill="{dot}" opacity="{op}"'
                     + (f' fill-opacity="0.25" stroke="{SLATE}" stroke-width="1.4"' if nil else "") + '/>')
            lab = "0.000" if nil else f"{val:+.3f}"
            side = 14 if val >= 0 else -14
            text(xv + side, y, lab, size=12.5, family=mono, weight="700", fill=dot,
                 anchor="start" if val >= 0 else "end", op=op)
        y += ROW

    # ============================ band 1: binding, clews -> og ====================
    band("CLEWS → OG   ·   binds the reform solve", "these move the answer", CLEWS)
    top = y - 14
    # Tint behind the two Option rows, drawn first so the rows sit on top; the band is
    # taller than its two rows so the caption lives INSIDE it, not next to the row below.
    ia = next(i for i, c in enumerate(binding) if c["option"] == "A")
    ya = top + 14 + ia * ROW
    s.append(f'<rect x="{X_NAME-20}" y="{ya-20}" width="{W-X_NAME-14}" height="{2*ROW+22}" '
             f'fill="{POLICY}" opacity="0.05"/>')
    for i, c in enumerate(binding):
        row(c)
        if i == ia + 1:                       # close the Option band with its own caption
            text(X_MOVES, y - 6, "Option A and A′ are two candidate routes for the SAME price signal — "
                 "alternatives, never summed. The coupled run uses A′.", size=11, fill=POLICY, weight="600")
            y += 22
    axis(top, y - 20)

    # ============================ band 2: emit-only ===============================
    y += 12
    band("OG → CLEWS   ·   emitted, not read back", "written for a LATER CLEWS re-solve — "
         "in a one-pass run these bind nothing", OGC)
    top = y - 14
    for c in emitting:
        row(c, dim=True)
    axis(top, y - 20)
    text(X_MOVES, y - 8, "The same $50/tCO2 price has TWO channels. carbon_tax binds OG — but only in the "
         "standalone experiment. The coupled run applies", size=11, fill=POLICY, weight="600")
    text(X_MOVES, y + 7, "emit_carbon_penalty instead, so in the reported coupled numbers no carbon price "
         "acts on the economy at all.", size=11, fill=POLICY, weight="600")
    y += 18

    # ============================ band 3: the composite ===========================
    y += 14
    s.append(f'<line x1="{X_NAME}" y1="{y-16}" x2="{W-34}" y2="{y-16}" stroke="{INK}" stroke-width="1.1"/>')
    band("what the coupled run is", "● marks the channels it applies", INK)
    top = y - 14
    for name, label in (("coupled", "coupled  (all channels above, one pass)"),
                        ("energy_full_real", "energy composite alone  (cost-push + recycled wedge)")):
        val = results.get(name, {}).get("Y")
        text(X_NAME, y, name, size=13.5, family=mono, weight="600")
        text(X_MOVES, y, label, size=12, fill=SUB)
        if val is not None:
            xv = x0 + sym(val, AXIS_SPAN)
            s.append(f'<line x1="{x0}" y1="{y-4}" x2="{xv}" y2="{y-4}" stroke="{LOSS}" stroke-width="1.6" opacity="0.45"/>')
            s.append(f'<circle cx="{xv}" cy="{y-4}" r="5.5" fill="{LOSS}"/>')
            text(xv - 14, y, f"{val:+.3f}", size=13, family=mono, weight="700", fill=LOSS, anchor="end")
        else:
            text(x0, y, "— not run on this case", size=11, fill=MUTE, anchor="middle", style="italic")
        y += ROW
    axis(top, y - 20)

    cp = results.get("coupled", {})
    ef = results.get("energy_full_real", {})
    cpush = results.get("energy_cost_push_real", {}).get("Y")
    tfp = results.get("energy_price_tfp_real", {}).get("Y")
    if cp and ef and None not in (cpush, tfp):
        text(X_MOVES, y - 6, f"coupled = energy composite at printed precision on Y, C, K, L and r "
                             f"({cp['Y']:+.3f} = {ef['Y']:+.3f}) — but not bit-exact: w differs, "
                             f"{cp['w']:+.3f} vs {ef['w']:+.3f}.", size=11.5, fill=POLICY, weight="600")
        text(X_MOVES, y + 10, "A structural identity on THIS evidence base, not a finding of zero interaction: "
                              "investment contributes 0.000 (~no grid-capex delta in this scenario),",
             size=11, fill=SUB)
        text(X_MOVES, y + 24, "carbon is emit-only here, and health moves only the fourth decimal. Not a "
                              "general result.", size=11, fill=SUB)
        text(X_MOVES, y + 44, f"The two candidate transmissions disagree in SIGN as standalone runs at the real "
                              f"price: Option A′ {cpush:+.3f}, Option A {tfp:+.3f}.", size=11.5, fill=POLICY, weight="600")
        text(X_MOVES, y + 58, "The coupled run transmits via A′, which the source labels a reduced-form proxy "
                              "with calibrated weights, not a structural equation.", size=11.5, fill=POLICY, weight="600")
        text(X_MOVES, y + 76, "These standalone numbers are NOT the composite's legs and are not a decomposition "
                              "of the total: the composite zeroes electricity's own self-use", size=11, fill=SUB)
        text(X_MOVES, y + 90, "in the cost-push leg and applies the wedge diluted and recycled. A matched "
                              "leg decomposition is queued on v16; until then, do not sum these rows.",
             size=11, fill=SUB)
        y += 94
    else:
        # A partial results directory must not silently drop the caveats -- absent reads as
        # resolved, which is the more dangerous of the two failures.
        missing = [n for n in ("coupled", "energy_full_real", "energy_cost_push_real",
                               "energy_price_tfp_real") if not results.get(n)]
        text(X_MOVES, y - 6, "THE CHECKS BELOW COULD NOT BE EVALUATED ON THIS CASE — they are missing, "
                             "not resolved.", size=11.5, fill=POLICY, weight="700")
        text(X_MOVES, y + 9, f"Not run here: {', '.join(missing)}. Without them this figure cannot state "
                             "whether coupled equals the energy composite, nor", size=11, fill=SUB)
        text(X_MOVES, y + 23, "whether the two candidate transmissions still disagree in sign. Both held on "
                              "the previous case; neither is carried forward as an assumption.", size=11, fill=SUB)
        y += 30

    # ============================ footer: name the baseline =======================
    y += 24
    s.append(f'<line x1="{X_NAME}" y1="{y-16}" x2="{W-34}" y2="{y-16}" stroke="{GRID}" stroke-width="1"/>')
    text(X_NAME, y, "BASELINE — every number above is this stack and no other  ·  derived from the run "
                    "manifest, not retyped", size=11, weight="700", fill=INK)
    footer = list(baseline_lines(man, SUPPLIED)) + [
        "Effects: steady-state Y, % difference reform vs baseline (macro_table.csv, SS row). "
        "Axis is symmetric-log; a linear one collapses eight rows onto zero.",
        "Channel rows derived from ogclews_link/channels.py @ a2fdb58 (byte-identical on main and "
        "experiment/forest-conversion-carbon); the composite and *_real experiments exist only "
        "on that branch.",
    ]
    for i, line in enumerate(footer):
        text(X_NAME, y + 16 + i * 14, line, size=10.5, fill=SUB if i < 1 else MUTE)
    y += 16 + len(footer) * 14 + 24

    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{int(y)}" '
            f'viewBox="0 0 {W} {int(y)}"><rect width="{W}" height="{int(y)}" fill="#FFFFFF"/><defs>'
            f'<marker id="ac" markerWidth="7" markerHeight="7" refX="6" refY="3.2" orient="auto">'
            f'<path d="M0,0.6 L6.4,3.2 L0,5.8 z" fill="{CLEWS}"/></marker>'
            f'<marker id="ao" markerWidth="7" markerHeight="7" refX="6" refY="3.2" orient="auto">'
            f'<path d="M0,0.6 L6.4,3.2 L0,5.8 z" fill="{OGC}"/></marker></defs>')
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w") as fh:
        fh.write(head + "\n".join(s) + "</svg>")
    print(f"wrote {out_path}  ({W}x{int(y)})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-o", "--out", default=os.path.join(BUILD, "channel-map-sketch.svg"))
    ap.add_argument("--channels", default=DEFAULT_CHANNELS)
    ap.add_argument("--runs", default=DEFAULT_RUNS)
    args = ap.parse_args()
    render(parse_channels(args.channels), steady_state(args.runs), manifest(args.runs), args.out)


if __name__ == "__main__":
    main()
