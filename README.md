# ogclews-link

Couples a country's **CLEWS/OSeMOSYS** energy scenarios to its **OG-Core** macro model and reports the
economic results. This page gets you from zero to a solved Philippine example — about 30 minutes, most
of it solver time.

> **Status, December 2026 — read this first.** The linker code here is now the `oglink` package, the
> same code MUIOGO ships (`EAPD-DRB/MUIOGO`, folder `oglink/`); this repository is where it is
> developed. The walkthrough below predates two changes and does **not** currently run end to end:
> - The electricity price now values the power plants' inputs at the model's own commodity prices,
>   which needs `CommodityMarginalPrice.csv` in each CLEWS run's `csv/` folder. The `Philippines_v9`
>   example data predates that file, so `run coupled` stops before solving and says so. Use a case
>   solved with current MUIOGO, or regenerate the run's result files with it (no new solve needed).
> - A run no longer draws figures. Build them afterwards with
>   `uv run python -m oglink.viz --coupled-run ./oglink_runs/coupled` (this writes `index.html`).
>
> The one-script quick start relies on both, so it is affected too. A refreshed example is planned.

## Quick start — one script

```bash
curl -fsSL https://raw.githubusercontent.com/marcelolafleur/ogclews-link/main/scripts/test-drive.sh -o test-drive.sh
bash test-drive.sh
```
It downloads the solved Philippine CLEWS case, installs OG-PHL and the link (including Python — it
needs nothing pre-installed beyond git/curl/unzip), runs the coupled example, and opens the results
deck. Safe to re-run; a second run takes ~8 minutes. When it mentions the health channel skipping,
that's expected — see [DATA.md](DATA.md) to enable it (~5 minutes).

The manual steps below do the same thing, if you'd rather see each one.

**On Windows:** the one-script quick start is macOS/Linux only, but the manual steps below all work
from PowerShell with two substitutions — in step 1 use `Expand-Archive` instead of `unzip`, and in
step 3 run the installer as

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 --og-path ..\OG-PHL
```

(or `python scripts\setup.py --og-path ..\OG-PHL` if you already have Python). Join the multi-line
`\`-continued commands onto one line.

## 1) Make a working folder and get the Philippine CLEWS data

```bash
mkdir ogclews-test
cd ogclews-test
curl -LO https://github.com/marcelolafleur/ogclews-link/releases/download/phl-test-data/Philippines_v9_250116.zip
unzip Philippines_v9_250116.zip
mv WebAPP/DataStorage/Philippines_v9 .
```
This is a solved CLEWS case (baseline `Base_v9` and reform `PEP_v9`) — you don't need MUIOGO to run
this example. (If you have MUIOGO with `Philippines_v9` already installed, you can skip the download
and point step 4 at `<MUIOGO>/WebAPP/DataStorage/Philippines_v9` instead.)

## 2) Get OG-PHL on the multi-industry calibration

```bash
git clone https://github.com/EAPD-DRB/OG-PHL.git OG-PHL
cd OG-PHL
git fetch origin pull/63/head:m8 && git checkout m8
uv sync
cd ..
```

## 3) Install the ogclews-link

```bash
git clone https://github.com/marcelolafleur/ogclews-link.git
cd ogclews-link
./scripts/setup.sh --og-path ../OG-PHL
```

**Checkpoint** — this must show a line starting `[x] og-phl` and ending `couplable=1`:
```bash
uv run oglink models list
```
If MUIOGO is installed, the link uses the OG models MUIOGO installed; this registration only fills in
models MUIOGO lacks. Every run prints which one it used.

## 4) Run

```bash
uv run oglink run coupled \
  --clews-base   ../Philippines_v9/res/Base_v9/csv \
  --clews-reform ../Philippines_v9/res/PEP_v9/csv \
  --out ./oglink_runs
```
- To couple to an OG baseline exactly as its owner built and solved it, add
  `--og-baseline <solved run folder>` (for example the country's `OUTPUT_BASELINE`). This is the
  recommended way: without it the link builds its own baseline from the country's files.
- About **20 minutes** the first time (baseline + reform); it prints solver iterations throughout.
  Later runs reuse the baseline and take ~8 minutes.
- If it asks for a UN API token, press return — none is needed.
- The health channel's data now ships with the repository for the Philippines, Ethiopia, Indonesia
  and South Africa (see [DATA.md](DATA.md)); for other countries it skips and says so.
- To change a linker setting for one run, put only what you change in `oglinkParams.json` in the CLEWS
  run folder (or name a file with `--params`); for a country, use a `parameters` block in its countries
  entry. For example, where the country's air pollution comes from (power, transport, households, ...)
  defaults to the bundled McDuffie et al. (2021) table and can be changed sector by sector (see
  [DATA.md](DATA.md#changing-the-linkers-settings-including-the-source-shares)).

## 5) Check the results

In `./oglink_runs/coupled/`:
- Figures: build them with the `oglink.viz` command in the status note above.
- **`macro_table.csv`** — % change (reform vs baseline) in GDP, consumption, capital, labour, r, and w,
  by year and at the steady state. (The expected values this page used to quote came from the old
  electricity price and no longer apply.)
- **`oglink_manifest.json`** — what ran, channel by channel, including the energy-price source.

---
More detail: [DATA.md](DATA.md) (health data), [VALIDATION.md](VALIDATION.md) (how results are
checked), `docs/` (design notes and the test plan). To change the energy scenarios themselves you'll
need MUIOGO — this example uses the shipped, already-solved case.
