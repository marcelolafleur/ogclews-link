# Emissions → health: the outdoor-air method (source by source)

How the health channel turns CLEWS PM2.5 emissions into a change in outdoor-air deaths and illness.
Rewritten 2026-12-09, when the channel moved from one lumped multiplier to a source-by-source
calculation. Code: `oglink/air_quality.py` (the air change) and `channels.health` (deaths, illness, OG).

## The chain

1. **Emissions by source (CLEWS).** PM2.5 emissions by technology, base and reform.
2. **Each source's share of the air (McDuffie et al. 2021).** The share of the country's
   population-weighted outdoor PM2.5 that comes from each of 20 sectors (power from coal, road transport,
   household biomass, dust, ...), for 2017.
3. **Cleaner air → fewer deaths (GBD).** The concentration-response curve, as an elasticity at the
   country's exposure.
4. **Deaths and illness → the economy (OG).** Deaths by age change the population; illness changes
   effective labour.

```
air change    = Σ_sectors  share of the air(s)  ×  % change in CLEWS emissions(s)
burden change = elasticity × air change
deaths change = GBD outdoor-PM2.5 deaths × burden change
labour gain   = −GBD working-age YLD rate × burden change   (by age)
```

## Why it changed

The old channel multiplied power's share of the air (9.8% for the Philippines) by the change in **all**
CLEWS PM2.5 emissions (households, ships, vehicles, power together). The two did not describe the same
thing. In the Philippine GOLD case (`GOLD_BASE` vs `GOLD_PEP`, 2025–2034):

| | Old (lumped) | New (source by source) |
|---|---|---|
| What moves the air | All CLEWS PM2.5 −14.9% × power's 9.8% share | Each sector's own change × its own share |
| Outdoor PM2.5 | −1.5% (9.8% × −14.9%) | **−3.1%** |
| Deaths a year (43,951 × 0.84 × change) | ≈ −540 | **≈ −1,140** |

Most of the new figure is coal power: 5.8% of the air × −44.5% emissions = −2.6 points. Road transport
adds −0.5 points. Household coal cooking, 43% of CLEWS's PM2.5 in this case (an artifact of the case's
cooking calibration), barely matters, because McDuffie gives household coal only 1.0% of the air.

## Year by year

The air change is computed for every year from the OG start year to the end of the CLEWS horizon. Each
year's burden change (elasticity × that year's air change) builds up into its full health effect over
`health_phase_in_periods` years (5 by default; for a one-time step this is exactly the old ramp), and the
last value is held after CLEWS's horizon. Both effects follow this path:

- **Illness:** effective labour in each model year is scaled by that year's built-up burden change.
- **Deaths:** the mortality shock follows the same path over the years it still moves (up to 60), and its
  size is matched to the deaths in the year the effect is largest. OG-Core then holds the last year's
  rates. (Checked: OG-Core 0.25.0 builds the population with a 33-year shock window.)

This matters. In the GOLD case the reform keeps cleaning the air after the first decade:

| Year | Outdoor PM2.5 | Deaths a year, after build-up |
|---|---|---|
| 2025 | −2.6% | 0 |
| 2030 | −3.5% | −1,260 |
| 2040 | −4.9% | −1,530 |
| 2050 | −7.6% | −2,310 |
| 2053 | −8.1% | −2,800 |

The old ten-year average (−3.2%, about −1,180 deaths) held from 2030 on would understate the long-run
effect by more than half.

## Shares that move over time

McDuffie's shares describe 2017. By default (`pm25_shares_follow_clews`), each modelled sector's
contribution to the air grows or shrinks with its own **baseline** emissions in CLEWS from that year (the
nearest CLEWS year is used; 2020 for the GOLD case). Sectors CLEWS does not model, or represents too
thinly, keep their contribution. The reform is compared with this moving baseline. Shares a user gives as a
path through time are used as given.

In the GOLD case this moves the result only slightly (−3.08% fixed, −3.19% moving), but it carries the
case's cooking artifact into the shares: CLEWS moves household biomass ×0.38 by 2025 and to zero by 2034,
and household coal ×9 to ×16. The run flags any sector moved more than threefold, as a possible
calibration artifact; `pm25_shares_follow_clews: false` keeps the shares fixed.

## How technologies are assigned to sectors

The linker setting `pm25_tech_sectors` is an ordered list of `[pattern, sector]` rules. Each rule is
matched against the technology code **without its country prefix** (`PHL_POW_PP_COAL` → `POW_PP_COAL`),
so `PRO_*` (fuel production) cannot catch `PHL_FSH_PRO_LIQ` (a fishing technology). The defaults follow
the CLEWS template's sector codes:

| CLEWS code | McDuffie sector |
|---|---|
| `POW_*COAL*`, `PRO_*COAL*` | energy (coal) |
| other `POW_*`, `PRO_*` | energy (non-coal) |
| `INDU_*`/`IND_*`, coal or not | industry (coal / non-coal) |
| `HOU_*COAL*`, `HOU_*BIOM*`, other `HOU_*` | residential coal / biofuel / other |
| `SER_*`, `COM_*` | commercial |
| `TRA_*RAIL*`, `*SHIP*`, `*AVI*` | non-road transport |
| other `TRA_*` | road transport |
| `FSH_*`, `AGR_*` | other combustion (fuel used in fishing and farming) |

Rules set for a country or a run are tried before the defaults. A rule may target a McDuffie group
(`energy`, `residential`, `transport`, ...), which moves all its sectors together, or `none` to leave a
technology out on purpose.

## Checks built into the method

- **Every emitter is assigned.** A technology that emits PM2.5 and matches no rule stops the run before
  any solve, with its name and its share of CLEWS's PM2.5.
- **Thin sectors are not trusted.** A sector whose technologies make less than `pm25_min_clews_share_pct`
  (default 1%) of CLEWS's PM2.5 counts as unchanged. In the GOLD case, CLEWS gives non-coal power PM2.5
  from one small gas plant that closes in the reform; without this check, that would read as "non-coal
  power −100%" applied to McDuffie's full 4.0% share, more than doubling the result.
- **Switch a source off.** If coal power's emissions go to zero, the air changes by exactly coal power's
  share (tested). Deaths then change by elasticity × share; that is the marginal effect, about 84% of the
  average-attribution figure McDuffie reports for the Philippines.
- **Emission-factor scale cancels.** Each sector's change is a percentage, so an emission factor ten times
  too large in CLEWS gives the same answer (tested).
- **The run prints the sector table** before solving, and the run record keeps it.

## Settings (oglink/data/oglink_default_parameters.json)

| Setting | Default |
|---|---|
| `pm25_source_shares` | the McDuffie row for the country; change sectors, or replace with a local study |
| `pm25_shares_area` | the country's name (e.g. `"Manila"` for a city case) |
| `pm25_tech_sectors` | the rules above |
| `pm25_min_clews_share_pct` | 1.0 |
| `pm25_shares_follow_clews` | true |
| `pm25_shares_year` | the table's year (2017) |
| `pm25_crf_elasticity` | the country's value in `pm25_health.json` |
| `health_phase_in_periods` | 5 |

## Data

| Input | Source | Values |
|---|---|---|
| Shares of the air by sector | McDuffie et al. 2021, Supplementary Data 1, 2017; verified cell by cell against the published file (`oglink/data/mcduffie2021_provenance.json`) | e.g. Philippines: coal power 5.8, non-coal power 4.0, road 5.0, household biofuel 15.5, industry 17.1 |
| Concentration → deaths | GBD MR-BRT and GEMM (Burnett et al. 2018) | elasticity ~0.76–0.86 over 15–40 µg/m³, falling as exposure rises |
| Exposure | McDuffie Supplementary Data 1 | PHL 18.4, IDN 18.0, ZAF 28.8, ETH 32.6 µg/m³ |
| Deaths and illness totals, by age | the country's GBD 2023 export (`IHME-GBD_2023_DATA/`) | PHL 43,951 deaths (2023) |

| Country | Exposure µg/m³ | Elasticity* |
|---|---|---|
| Philippines | 18.4 | 0.84 |
| Indonesia | 18.0 | 0.84 |
| Ethiopia | 32.6 | 0.76 |
| South Africa | 28.8 | 0.78 |

*Read from the concave curve at each exposure; recompute from the GEMM/MR-BRT parameters when precision
matters.

## In the OG model

1. **Mortality → population.** The deaths change is the target for `health_pop.disease_pop`, which adds
   the change to the baseline's own age-specific mortality as a clean marginal (shocked minus zero-shock),
   shaped by GBD deaths by age (mostly elderly, so the GDP effect is small). It phases in over
   `health_phase_in_periods`.
2. **Illness → productivity.** Effective labour `e` by age is scaled by the burden change times the GBD
   working-age YLD rate. This is the main output effect.

## Known limits

- **Moving shares trust CLEWS's baseline trends.** Where those are calibration artifacts (Philippine
  cooking), the shares inherit them; the run flags large moves.
- **Gases that form particles** (SO₂, NOx, NH₃) are assumed to move with each sector's PM2.5. True for
  fuel switching; wrong for, say, scrubbers that cut sulphur without cutting coal. Fixing it needs CLEWS to
  track those gases and a source–receptor model such as TM5-FASST.
- **Where a plant is** does not matter in this method; the share is the sector's national average.
- **Deaths are scaled from GBD's 2023 total** in every year; the baseline burden will itself change with
  an ageing population and with the baseline's own air.
- **The same burden change scales illness and deaths**; the morbidity curve is close to, not the same as,
  mortality's.
- **Income groups** get the same mortality change (open item from the boundary check).

## Indoor smoke: a separate channel, still to build

Cooking with wood, charcoal, coal or kerosene exposes people indoors. GBD counts this separately
("household air pollution from solid fuels"), with a burden of the same order as outdoor air worldwide. This
outdoor channel counts household fuels only for the smoke they add to **outdoor** air (McDuffie's
residential share). The indoor channel will use the share of households cooking with polluting fuels (from
CLEWS cooking by fuel) and a separate GBD export, combined with the outdoor channel as GBD combines them.
Before it can be trusted, the Philippine case's cooking calibration needs fixing: from 2021 it switches all
cooking to coal and uses no LPG.

## Citations

- McDuffie, E.E. et al. (2021). Source sector and fuel contributions to ambient PM2.5 and attributable
  mortality across multiple spatial scales. *Nature Communications* 12:3594. doi:10.1038/s41467-021-23853-y.
- Burnett, R. et al. (2018). Global estimates of mortality associated with long-term exposure to outdoor
  fine particulate matter. *PNAS* 115(38):9592–9597 (GEMM); GBD 2019 MR-BRT.
