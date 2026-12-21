# Agent operating rules for ogclews-link

Rules any AI agent (and human) must follow when working in this repo. Written after a full battery
ran stale code via import shadowing (2026-07-07) — these are load-bearing, not style.

## Before ANY model run (solve, battery, `run <experiment>`)

1. **Verify the branch of every repo involved** — this link worktree, the OG model the run uses (it
   prints `OG model: ... from ...`: MUIOGO's installed models, unless `$OGLINK_MODEL_REGISTRY` names a
   development override), and MUIOGO. Print branch + HEAD.
   Do not launch from memory of what they were.
2. **Verify what the interpreter actually imports.** The link venv is typically an *editable install*
   that can point at a DIFFERENT worktree/branch than your cwd, and a script invocation puts the
   script's own directory (not the repo root) at `sys.path[0]`:

   ```
   <venv-python> -c "import oglink; print(oglink.__file__)"
   ```

   The printed path MUST be inside the worktree you intend to test. For the OG side, check
   `import ogphl, ogcore` the same way with the registered `env_python`.
   **Third vector — cwd:** `python -c ...` and `python script.py` put the cwd / script dir at
   `sys.path[0]`, so running from ANOTHER checkout's root imports THAT checkout's `oglink/`
   regardless of which venv you use. Always run from the worktree under test (console scripts are
   immune — they don't put cwd on `sys.path`). Launch wrappers must assert the resolved path.
3. **Each worktree gets its own venv** (`python -m venv .venv && .venv/bin/pip install -e .`).
   Entry scripts that must run from any checkout pin `sys.path.insert(0, REPO)` **and assert** the
   resolved `oglink.__file__` is under `REPO` (see `experiments/run_battery.py`).
4. **Run as a user would**: the documented CLI (`oglink run <exp> --clews-base ... --clews-reform ...`)
   from the checkout's own venv. Not ad-hoc scripts with inherited env state.
5. **Contamination heuristic**: if a fresh run reproduces a number from a known-buggy earlier run,
   assume the wrong code ran. Stop, re-verify imports, and never commit/bless those outputs.

## Environments (this project is deliberately cross-env)

- **link env**: numpy/pandas only — NO ogcore. It subprocesses the OG model's own interpreter
  (from the registry) for every solve. Nothing about a solve should import ogcore in the link env.
- **OG model env**: the registry entry's `env_python` (e.g. OG-PHL's worktree venv).
- **OG baseline: use the model as its owner built it.** Pass `--og-baseline <solved run folder>` (a
  folder OG-Core's runner wrote: `model_params.pkl`, `SS/`, `TPI/` — a country example's
  `OUTPUT_BASELINE`, or a MUIOGO OG run). The link copies that run's saved model and changes it only by
  direct assignment, so the baseline's population, calibration and adjustments are exactly the run's.
  Without it, the link builds a baseline from the country's files (the older fallback, which replaces the
  country's calibrated demographics with its own download; see `docs/design/boundary-check-2026-12.md`).
- **CLEWS inputs**: MUIOGO run-output csv dirs (`.../DataStorage/<case>/res/<run>/csv`), passed
  explicitly via `--clews-base/--clews-reform` (or `$OGLINK_CLEWS_BASE/REFORM`). Do not export those
  env vars globally in a shell that will also run pytest — two tests change behavior when real CLEWS
  dirs are visible.

## This repo and MUIOGO's copy of the linker

MUIOGO ships the linker as `oglink/` (EAPD-DRB/MUIOGO). **This repo is where it is developed**; changes
flow from here to MUIOGO, never the other way round, so the two copies cannot drift apart again (they
did, for two months in 2026, and had to be reconciled by hand). Keep every shared file (package, tests,
bundled data) byte-identical to MUIOGO's at each sync. Research-only code MUIOGO does not ship (the
figure deck `oglink.viz`, `env_accounts.py`, the superseded `clews_driver.py`, and helpers appended to
`report.py` / `muiogo_run.py` under a "research-only" comment) stays clearly marked so a sync can tell
the two apart.

A sync into MUIOGO is a release: `python scripts/sync_to_muiogo.py <MUIOGO checkout>` copies the shared
files from a commit, leaves the research-only parts out, and records the commit in MUIOGO's
`oglink/SYNCED_FROM` (`--check` only reports differences). MUIOGO-AI runs MUIOGO's copy, so a change
here reaches MUIOGO-AI users only after it is released into MUIOGO and MUIOGO-AI's MUIOGO pin moves.

## Orchestration

The main loop orchestrates and verifies; execution is delegated by the **checklist test**: work with
a written checklist + verifiable output routes DOWN (Opus 4.8 = anything a human sees / big
decisions; Sonnet 5 = standard work from a clear spec; Haiku 4.5 = scoped grunt work, always with
grep); judgment that can't be written down stays UP. Every delegation ships a brief stating, per
step, what you should SEE if it worked; the likeliest failure + countermove; the stop-and-report
conditions; and a flag list of anything unverified. Judgment lives in files (this one, checklists,
skills), so executors run them mechanically and report PASS/FAIL with evidence. The orchestrator
spot-checks results before acting on them; executors never bless their own output.
