# Health-channel data and provenance

The health channel needs two separate country inputs:

- GBD 2023 ambient-PM2.5-attributable deaths and disability by age: the baseline burden and age profiles.
- The country's emissions-to-health multiplier in `oglink/data/pm25_health.json`: the energy-sector
  contribution to ambient PM2.5 multiplied by the approximate concentration-response elasticity.

The multiplier does not replace the burden CSV. The current channel stages a mortality shock and
changes effective labour from the reform's emissions change; it does not constrain CLEWS activity.

## Bundled country coverage

All bundled files describe 2023, Both sexes, All Population, and the risk **Ambient particulate matter
pollution** (`rei_id=86`). They contain Deaths and YLDs, with Number, Rate and Percent metrics.

| Country | CSV under `IHME-GBD_2023_DATA/` | Records | Multiplier |
| --- | --- | ---: | --- |
| Philippines | `IHME-GBD_2023_DATA-a2dc02fe-1.csv` | 1,118 | Present |
| Indonesia | `IHME-GBD_2023_DATA-IDN.csv` | 1,118 | Present |
| South Africa | `IHME-GBD_2023_DATA-ZAF.csv` | 1,118 | Present |
| Ethiopia | `IHME-GBD_2023_DATA-ETH.csv` | 1,118 | Present |
| Brazil | Deferred by user | — | Not yet calibrated |

Brazil is explicitly deferred at the user's request for this change. Its estimates exist in GBD 2023,
but a matching age-specific export has not yet been obtained. The official detailed-data endpoints
require an IHME sign-in. Aggregate or age-standardised published
Brazil totals cannot supply the missing age profiles or YLD inputs. No replacement country or
synthetic burden is used. A country without a matching default CSV takes the existing health-channel
skip path; this is not a validated estimate of zero health effects.

## Source of the recovered country extracts

Indonesia, South Africa and Ethiopia were recovered from the original linker's multi-country export:

- Repository: <https://github.com/marcelolafleur/ogclews-link>
- Revision: `4134763e00234cd499cd744b36e400888f228278`
- File: `IHME-GBD_2023_DATA/IHME-GBD_2023_DATA-a20a92ea-1.csv`
- Immutable source: <https://raw.githubusercontent.com/marcelolafleur/ogclews-link/4134763e00234cd499cd744b36e400888f228278/IHME-GBD_2023_DATA/IHME-GBD_2023_DATA-a20a92ea-1.csv>
- Source SHA-256: `81ce2033f8fa3f5479354d12d882651754d562f5f7c8294dff76eee113da7ab1`

Each new CSV retains the original header and original records byte-for-byte, selecting its country and
Deaths/YLDs measures. Numeric text and uncertainty bounds are not reformatted or rounded. The
Philippines CSV is unchanged: all its 1,118 records have identical values and uncertainty bounds in the
recovered export. File hashes and record counts are in `IHME-GBD_2023_DATA/sources.json`. The source
export's original citation is preserved in `citation.txt`.

## Refreshing or adding a country

Download from the [IHME GBD Results tool](https://vizhub.healthdata.org/gbd-results/), retaining the
citation and recording the export's provenance and hashes. Use these selections for a comparable file:

- GBD round and year: **GBD 2023 / 2023**.
- Context: **Risk**; risk: **Ambient particulate matter pollution** (`rei_id=86`).
- Population group: **All Population**; sex: **Both**.
- Location: the exact country's name, including **Brazil** for the outstanding extract.
- Measures: **Deaths** and **YLDs (Years Lived with Disability)**.
- Metrics: **Number** and **Rate**; Percent may also be retained.
- Causes: **All causes**, **Ischemic heart disease**, **Stroke**, **Chronic obstructive pulmonary
  disease**, and **Diabetes mellitus type 2**.
- Ages: `<1 year`, `12-23 months`, `2-4 years`, then five-year bins `5-9` through `90-94`, and `95+`.
  `All ages` may also be retained for totals. Do not substitute age-standardised rates for age-specific
  rates or sum overlapping summary age groups.

`CountryConfig.gbd_year` selects the observation year. Automatic file discovery requires a matching
country, year, population group, sex, risk and All-causes Deaths/Rate record. The readers subsequently
validate the mortality age support and morbidity inputs. Explicit `gbd_burden_csv` settings, including
`None`, override discovery. A new country's multiplier needs its own sourced calibration; the existing
fallback to a multiplier of 1.0 is approximate and produces a warning.

## Source shares of ambient PM2.5 (McDuffie et al. 2021)

`oglink/data/mcduffie2021_pm25_source_shares.csv` gives, for 2017, the share of population-weighted
ambient PM2.5 that comes from each of 20 emission sources (power, industry, road and non-road transport,
household fuels, agriculture, dust and others) for world regions, 204 countries and some sub-national
areas. It is taken from Supplementary Data 1 of McDuffie et al. (2021), *Nature Communications* 12,
3594, [doi:10.1038/s41467-021-23853-y](https://doi.org/10.1038/s41467-021-23853-y), published under
CC BY 4.0.

`oglink/data/mcduffie2021_provenance.json` records the download link, the fingerprints (SHA-256) of
both the published spreadsheet and our table, and what was changed. In short, every kept value is the
published one. We dropped confidence bounds and disease-specific columns and added one summed column,
`energy_total_pct`. On 2026-12-09 all 425 rows were compared cell by cell with the published sheet and
found identical. Areas with no estimate in the source (for example Suva) show `-` throughout.

To re-check, download the spreadsheet from the link in the provenance file and run
`tests/test_source_shares_data.py` with `OGLINK_MCDUFFIE_XLSX` set to its path.

## Using your own source shares

The bundled table is the default. A user can replace it with their own figures, for example from a
national source-apportionment study, in one of two places. The later one wins:

1. **For a country**, set `pm25_source_shares` in its entry of the countries file. A relative file path
   is read from the countries file's folder. `pm25_shares_area` instead picks a different row of the
   bundled table, such as a city (`"Manila"`) for a sub-national CLEWS case.
2. **For one run**, pass `--pm25-shares <number or CSV>` to `oglink run`.

The figures can take three forms:

| Form | Example | Meaning |
| --- | --- | --- |
| One number | `31.6` | % of PM2.5 from all the sources CLEWS models, taken together; CLEWS's own emissions mix splits it |
| Sector numbers (countries file) | `{"energy": 12.0, "road_transport": 6.5}` | % by sector; sectors not named are treated as unchanged |
| CSV file | `sector,share_pct` rows, optionally with a `year` column | as above; with years, shares change linearly between the years given |

Your figures **replace** the default, never top it up. Shares from two different studies describe two
different splits of the air, and mixing them can double-count a source. Before any model solves, the run
checks the figures: every share is a number between -100 and 100 (small negative shares are legitimate
and appear in McDuffie's table), they add up to at most 100, no sector appears twice, and with years every
year lists the same sectors. A mistake stops the run with a plain message. The run prints which layer it
used and how much of the air no listed sector accounts for. The run record (`oglink_manifest.json`,
`pm25_source_shares`) stores the layer, the source, the file's fingerprint and the shares themselves.

## Checks

From the repository root, with MUIOGO's Python and declared dependencies:

```sh
PYTHONPATH=oglink .venv/bin/python -m pytest -c oglink/pytest.ini oglink/tests
```

`test_health_data.py` checks all bundled country/year/risk identities, full-precision file hashes,
unique record keys, finite values and uncertainty bounds, disjoint mortality age-bin totals, mortality
and morbidity profiles, and the complete result-reading path from synthetic CLEWS emissions to real
country mortality and labour inputs. These checks do not launch an optimizer.

`test_source_shares_data.py` pins the McDuffie table to its recorded fingerprint, checks that each
area's source shares add up to 100, and checks that `pm25_health.json` quotes the table correctly.
`test_pm25_shares.py` checks the default, the override layers and the checks on user figures.
