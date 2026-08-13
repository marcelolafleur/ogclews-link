# Channel figures

Figures for the CLEWS↔OG linkage deliverables. Everything on them is derived from source and
from the runs' own artifacts; nothing is typed in. Rendered as plain SVG with the standard
library only, so there is no environment to build and nothing to install.

## Regenerate

```bash
python3 viz/channel_map.py                 # the channel ledger  -> build/channel-map-sketch.svg
python3 viz/aggregate_heatmap.py           # C/K/L/r/w companion -> build/aggregate-heatmap.svg
python3 viz/derive_channels.py             # the underlying table, to stdout
```

Point them at a different battery with `--runs`, and choose the output with `-o`:

```bash
python3 viz/channel_map.py --runs ~/Projects/ogclews-link-ieem/ogclews_runs_v16 -o build/channel-map-v16.svg
```

Outputs always land in this repo's `build/` unless `-o` says otherwise, whatever directory
you run from. `build/` is gitignored — figures are rebuilt, never committed.

## To look at the result

There is no SVG converter installed on the ieem machine. Serve the directory and open it in
a real browser:

```bash
python3 -m http.server 8791 --directory build
```

Do not judge a figure from `qlmanage` output: it forces a square thumbnail and crops the
right-hand columns, which looks exactly like a layout bug and is not one.

## What is derived, and what cannot be

`derive_channels.py` parses `ogclews_link/channels.py` with the AST rather than importing it,
so no interpreter environment is involved and none of the usual shadowing routes apply.
From the docstrings it derives each channel's direction, the quantity it carries, what it
mutates or writes, and whether it binds a one-pass run. A channel added to source without a
unit raises instead of quietly missing from a diagram.

Each run's `ogclews_manifest.json` supplies the rest: `channels[]` is the authoritative
record of what that run actually applied, and `provenance[]` gives each channel's realized
magnitude. Both are read, never copied — a typed magnitude is correct for one case and wrong
for the next, which is how a note reading "46 deaths averted" survived into a case where the
figure is 253.

Two fields are **not** recoverable from any run artifact: the ogcore build and the country
repo's branch. The link runs in an environment without ogcore, so nothing records it, and a
version string would not identify a build in any case — two local builds both report 0.19.1.
They are passed in as `SUPPLIED` and printed under a label saying so. If a content digest
ever lands upstream, that line becomes derived and the label goes.

## Conventions these figures follow

- **Name the baseline on the figure.** Any claim that something changed is relative to
  whatever supplied the comparison. The footer names build, case, scenario and run, and it
  names the definitions and the results separately: `channels.py` is byte-identical across
  branches, but the composite and `*_real` experiments exist only on the branch that
  produced the battery. Provenance attaches to columns, not to figures, so one footer line
  cannot cover two sources.
- **Direction is semantic.** `emit_` channels write an artifact for a later CLEWS re-solve
  and bind nothing in a one-pass run. They are drawn dashed and dimmed, with a hollow "binds
  nothing" chip rather than a zero. Symmetric arrows everywhere would be wrong, not loose.
- **A check that cannot be evaluated prints MISSING-NOT-RESOLVED** in red and names the
  absent experiments. Absent reads as resolved, so a caveat block that silently disappears
  against a partial results directory is more dangerous than one that fails loudly.
  Conclusions from a previous case are never carried forward implicitly.
- **Levelized cost, never shadow price.** The energy channels exchange a levelized cost; the
  manifest records `kind` and the busbar, so the figure evidences this rather than asserting
  it. The commodity-balance dual is opt-in and degenerate in this case.
- **Deviation axes are symmetric-log.** These results are heavy-tailed — eight of eleven
  channels sit under 0.05% against a headline near 0.5%, so a linear axis puts most of the
  figure on the centre line.
- **Numbers stay visible.** The number beside the dot, and inside the tile, is the data;
  colour and position are secondary cues. The heatmap's ramp is deliberately capped, because
  at full strength the two large negatives read as a solid block and pull the eye off
  everything else.

## Result directories are regenerable underneath you

Batteries get re-run. Treat `ogclews_runs*/` as read-only input that may change or be
partially populated mid-render, and re-render rather than caching numbers anywhere.
