"""Where each country's PM2.5 comes from: the source-share input of the health channel.

The health channel turns a change in CLEWS emissions by source into a change in the air people breathe.
For that it needs each source's share of the country's population-weighted ambient PM2.5. This module
supplies those shares from one of three layers, the last one given winning:

1. default  -- the bundled McDuffie et al. (2021) table, the row for the country (or ``pm25_shares_area``).
2. country  -- ``pm25_source_shares`` in the country's entry of the countries JSON.
3. run      -- ``--pm25-shares`` on the ``oglink run`` command line.

A layer REPLACES the one below it; it never merges into it. The shares describe one split of one
country's air and must come from one study: topping up McDuffie's power share with a local study's
figure while keeping McDuffie's other sectors would mix two inconsistent accounts.

A user layer can be given as:

* a single number, e.g. ``31.6`` -- the share (%) of PM2.5 from all the sources CLEWS models, taken as
  one sector called ``clews_sources``. Within that group, CLEWS's own emissions mix does the splitting.
* sector numbers, e.g. ``{"energy": 12.0, "road_transport": 6.5}`` -- shares (%) by sector. Sectors not
  named are "not attributed": treated as unchanged by the policy.
* a CSV file with columns ``sector,share_pct`` and optionally ``year``. With years, every year must list
  the same sectors; shares are interpolated linearly between the given years and held flat outside them.

Sector names are free text. The default uses McDuffie's 20 sector names (``energy_coal``,
``road_transport``, ...). Whatever names are used, the map from CLEWS technologies to sectors must use
the same ones. Shares are percentages. Small negative values are allowed, because source attribution by
switching a source off can give slightly negative contributions (McDuffie's table has some). Shares must
add up to at most 100.

Every resolved set of shares carries a record of its layer, its source and its file's fingerprint, which
the run manifest stores so a result can always be traced back to the shares it used.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from dataclasses import dataclass, field

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DEFAULT_TABLE = os.path.join(DATA, "mcduffie2021_pm25_source_shares.csv")
DEFAULT_PROVENANCE = os.path.join(DATA, "mcduffie2021_provenance.json")
SINGLE_SECTOR = "clews_sources"   # the one sector a single-number layer defines
SUM_TOLERANCE = 0.5               # percentage points above 100 allowed for rounding (McDuffie: max 100.4)
LAYERS = ("default", "country", "run")

SHARES_HELP = (
    "Give the shares as a single number (the % of PM2.5 from the sources CLEWS models), as sector "
    "numbers ({\"energy\": 12.0, ...}), or as a CSV with columns sector,share_pct[,year]. "
    "See oglink/pm25_shares.py and DATA.md.")


@dataclass(frozen=True)
class SourceShares:
    """Shares (%) of population-weighted ambient PM2.5 by source sector, with where they came from.

    ``by_year`` maps a year to ``{sector: share}``. A single entry keyed ``None`` means the shares hold
    for every year.
    """
    by_year: dict
    layer: str
    source: str
    path: str | None = None
    sha256: str | None = None
    data_year: int | None = None   # the year the estimates describe, when known (McDuffie: 2017)
    sectors: tuple = field(init=False)

    def __post_init__(self):
        if self.layer not in LAYERS:
            raise ValueError(f"layer must be one of {LAYERS}, got {self.layer!r}")
        if not self.by_year:
            raise ValueError(f"no shares given ({self.source}). {SHARES_HELP}")
        sector_sets = {tuple(sorted(s)) for s in self.by_year.values()}
        if len(sector_sets) != 1:
            raise ValueError(f"every year must list the same sectors ({self.source})")
        for year, shares in self.by_year.items():
            _check(shares, f"{self.source}" + (f", year {year}" if year is not None else ""))
        object.__setattr__(self, "sectors", next(iter(sector_sets)))

    def at(self, year: int | None = None) -> dict:
        """The shares for ``year``: interpolated between given years, flat outside them."""
        if None in self.by_year:
            return dict(self.by_year[None])
        if year is None:
            raise ValueError(f"shares from {self.source} vary by year; ask for a year")
        years = sorted(self.by_year)
        if year <= years[0]:
            return dict(self.by_year[years[0]])
        if year >= years[-1]:
            return dict(self.by_year[years[-1]])
        hi = next(y for y in years if y >= year)
        lo = max(y for y in years if y <= year)
        if hi == lo:
            return dict(self.by_year[lo])
        w = (year - lo) / (hi - lo)
        return {s: (1 - w) * self.by_year[lo][s] + w * self.by_year[hi][s] for s in self.sectors}

    def not_attributed(self, year: int | None = None) -> float:
        """The share (%) of PM2.5 no listed sector accounts for: treated as unchanged by the policy."""
        return max(0.0, 100.0 - sum(self.at(year).values()))

    def record(self) -> dict:
        """A JSON-ready description for the run manifest."""
        return {
            "layer": self.layer,
            "source": self.source,
            "path": self.path,
            "sha256": self.sha256,
            "data_year": self.data_year,
            "years": None if None in self.by_year else sorted(self.by_year),
            "shares_pct": {str(k) if k is not None else "all_years": v for k, v in self.by_year.items()},
        }


def _check(shares: dict, where: str) -> None:
    if not shares:
        raise ValueError(f"no sectors in {where}. {SHARES_HELP}")
    for sector, value in shares.items():
        if not isinstance(sector, str) or not sector.strip():
            raise ValueError(f"sector names must be non-empty text ({where}): got {sector!r}")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"share for {sector!r} must be a number ({where}): got {value!r}")
        if not -100.0 <= value <= 100.0:
            raise ValueError(f"share for {sector!r} is {value}%, outside -100..100 ({where})")
    total = sum(shares.values())
    if total > 100.0 + SUM_TOLERANCE:
        raise ValueError(f"shares add up to {total:.1f}%, more than 100% ({where})")
    if total <= 0.0:
        raise ValueError(f"shares add up to {total:.1f}%; at least one source must contribute ({where})")


def _sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def default_area(country) -> str:
    """The row of the McDuffie table used for ``country``: ``pm25_shares_area`` if set, else its name
    (the table writes spaces as underscores: 'South_Africa')."""
    area = getattr(country, "pm25_shares_area", None) or country.name
    return area.replace(" ", "_")


def default_shares(area: str) -> SourceShares | None:
    """McDuffie et al. (2021) shares for ``area`` (a country, region or sub-national area in the table),
    or None if the table has no row for it or no estimate there."""
    with open(DEFAULT_TABLE, encoding="utf-8", newline="") as f:
        row = next((r for r in csv.DictReader(f) if r["name"] == area.replace(" ", "_")), None)
    if row is None:
        return None
    shares = {k[:-4]: float(v) for k, v in row.items()
              if k.endswith("_pct") and k != "energy_total_pct" and v != "-"}
    if not shares:
        return None
    with open(DEFAULT_PROVENANCE, encoding="utf-8") as f:
        prov = json.load(f)
    return SourceShares(by_year={None: shares}, layer="default",
                        source=f"McDuffie et al. 2021 (doi:{prov['doi']}), row {row['name']!r}",
                        path=DEFAULT_TABLE, sha256=_sha256(DEFAULT_TABLE),
                        data_year=prov["year_of_estimates"])


def _read_csv(path: str, layer: str) -> SourceShares:
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    cols = set(rows[0]) if rows else set()
    if not {"sector", "share_pct"} <= cols:
        raise ValueError(f"shares file {path!r} needs columns sector,share_pct (and optionally year); "
                         f"found {sorted(cols)}")
    with_year = "year" in cols
    by_year: dict = {}
    for i, r in enumerate(rows, start=2):
        try:
            year = int(r["year"]) if with_year else None
            value = float(r["share_pct"])
        except (TypeError, ValueError) as e:
            raise ValueError(f"shares file {path!r}, line {i}: {e}") from e
        sector = (r["sector"] or "").strip()
        bucket = by_year.setdefault(year, {})
        if sector in bucket:
            raise ValueError(f"shares file {path!r}, line {i}: sector {sector!r} listed twice"
                             + (f" for {year}" if with_year else ""))
        bucket[sector] = value
    return SourceShares(by_year=by_year, layer=layer, source=f"shares file {os.path.abspath(path)}",
                        path=os.path.abspath(path), sha256=_sha256(path))


def load_shares(spec, layer: str, where: str = "") -> SourceShares:
    """A user layer from ``spec``: a number, a ``{sector: share}`` dict, a CSV path, or a number or
    path given as text (as from the command line)."""
    label = where or layer
    if isinstance(spec, SourceShares):
        return spec
    if isinstance(spec, str):
        text = spec.strip()
        try:
            spec = float(text)
        except ValueError:
            path = os.path.expanduser(text)
            if not os.path.isfile(path):
                raise FileNotFoundError(f"PM2.5 shares file {path!r} ({label}) not found. "
                                        f"{SHARES_HELP}") from None
            return _read_csv(path, layer)
    if isinstance(spec, bool):
        raise TypeError(f"PM2.5 shares ({label}): got {spec!r}. {SHARES_HELP}")
    if isinstance(spec, (int, float)):
        if not 0.0 < float(spec) <= 100.0:
            raise ValueError(f"PM2.5 share ({label}) must be above 0 and at most 100, got {spec}")
        return SourceShares(by_year={None: {SINGLE_SECTOR: float(spec)}}, layer=layer,
                            source=f"single number from {label}")
    if isinstance(spec, dict):
        return SourceShares(by_year={None: dict(spec)}, layer=layer, source=f"sector numbers from {label}")
    raise TypeError(f"PM2.5 shares ({label}): cannot use {type(spec).__name__}. {SHARES_HELP}")


def resolve_source_shares(country, run_spec=None) -> SourceShares | None:
    """The shares this run uses: the run layer if given, else the country layer, else the default.
    None when no layer has shares for the country (no McDuffie row and no override)."""
    if run_spec is not None:
        return load_shares(run_spec, "run", "--pm25-shares")
    spec = getattr(country, "pm25_source_shares", None)
    if spec is not None:
        if isinstance(spec, SourceShares):
            return spec
        return load_shares(spec, "country", f"the countries entry for {country.name}")
    return default_shares(default_area(country))
