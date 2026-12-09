"""PM2.5 source shares: the bundled default, the user's override layers, and their checks."""

from __future__ import annotations

import json

import pytest

from oglink import country as country_mod
from oglink.pm25_shares import (
    SINGLE_SECTOR,
    SourceShares,
    default_shares,
    load_shares,
    resolve_source_shares,
)

ENTRY = dict(name="Philippines", un_code="608", og_repo="og-phl", gdp_musd=461_600.0,
             og_start_year=2025, power_prefix="PHL_POW")


def _country(**extra):
    return country_mod.config_from_dict({**ENTRY, **extra})


def _csv(tmp_path, text, name="shares.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


# --- the default layer -------------------------------------------------------------------------


def test_default_is_the_countrys_mcduffie_row():
    s = resolve_source_shares(_country())
    assert s.layer == "default" and s.data_year == 2017 and s.sha256
    shares = s.at()
    assert shares["energy_coal"] == 5.8 and shares["energy_noncoal"] == 4.0
    assert shares["road_transport"] == 5.0 and shares["windblown_dust"] == 1.4
    assert len(shares) == 20 and "energy_total" not in shares   # the summed column is not a sector
    assert s.not_attributed() == pytest.approx(0.0, abs=0.5)


def test_default_handles_spaces_and_a_chosen_area():
    assert resolve_source_shares(_country(name="South Africa")).at()["energy_coal"] == 20.5
    manila = resolve_source_shares(_country(pm25_shares_area="Manila"))
    assert "'Manila'" in manila.source


def test_no_default_for_an_unknown_area_or_one_without_an_estimate():
    assert default_shares("Atlantis") is None
    assert default_shares("Suva") is None            # in the table, but no estimate there
    assert resolve_source_shares(_country(name="Atlantis")) is None


# --- user layers -------------------------------------------------------------------------------


def test_single_number_is_one_sector_for_all_clews_sources():
    s = resolve_source_shares(_country(pm25_source_shares=31.6))
    assert s.layer == "country" and s.at() == {SINGLE_SECTOR: 31.6}
    assert s.not_attributed() == pytest.approx(68.4)


def test_sector_numbers_replace_the_default_rather_than_merge():
    s = resolve_source_shares(_country(pm25_source_shares={"energy": 12.0, "road_transport": 6.5}))
    assert s.at() == {"energy": 12.0, "road_transport": 6.5}
    assert s.not_attributed() == pytest.approx(81.5)


def test_csv_without_years(tmp_path):
    path = _csv(tmp_path, "sector,share_pct\nenergy,12\nresidential,20\n")
    s = load_shares(str(path), "country")
    assert s.at(2040) == {"energy": 12.0, "residential": 20.0} and s.sha256 and s.path == str(path)


def test_csv_with_years_interpolates_and_holds_flat(tmp_path):
    path = _csv(tmp_path, "sector,year,share_pct\nenergy,2020,10\nresidential,2020,30\n"
                          "energy,2040,20\nresidential,2040,10\n")
    s = load_shares(str(path), "run")
    assert s.at(2030) == pytest.approx({"energy": 15.0, "residential": 20.0})
    assert s.at(2010) == {"energy": 10.0, "residential": 30.0}
    assert s.at(2050) == {"energy": 20.0, "residential": 10.0}
    with pytest.raises(ValueError, match="vary by year"):
        s.at()


def test_run_layer_beats_country_layer_beats_default(tmp_path):
    c = _country(pm25_source_shares={"energy": 12.0})
    assert resolve_source_shares(c).layer == "country"
    run = resolve_source_shares(c, run_spec="25")       # a number as typed on the command line
    assert run.layer == "run" and run.at() == {SINGLE_SECTOR: 25.0}
    path = _csv(tmp_path, "sector,share_pct\npower,9\n")
    assert resolve_source_shares(c, run_spec=str(path)).at() == {"power": 9.0}


def test_resolved_shares_pass_through_unchanged():
    c = _country()
    s = resolve_source_shares(c, run_spec=30)
    c.pm25_source_shares = s           # what the CLI does, so the health channel sees the same layer
    assert resolve_source_shares(c) is s


def test_relative_shares_file_is_read_from_the_countries_file_folder(tmp_path, monkeypatch):
    sub = tmp_path / "cfg"
    sub.mkdir()
    _csv(sub, "sector,share_pct\nenergy,11\n", name="local.csv")
    cfile = sub / "countries.json"
    cfile.write_text(json.dumps({"countries": [{**ENTRY, "name": "Testland", "un_code": "998",
                                                "og_repo": "og-tst",
                                                "pm25_source_shares": "local.csv"}]}))
    monkeypatch.chdir(tmp_path)        # a different working directory must not matter
    c = country_mod.resolve_country("Testland", config_file=str(cfile))
    assert resolve_source_shares(c).at() == {"energy": 11.0}


def test_record_is_json_ready():
    for s in (resolve_source_shares(_country()), load_shares(20, "run")):
        rec = json.loads(json.dumps(s.record()))
        assert rec["layer"] in ("default", "run") and rec["shares_pct"]["all_years"]


# --- checks ------------------------------------------------------------------------------------


@pytest.mark.parametrize("spec, match", [
    (0, "above 0"), (150, "above 0"),
    ({"energy": 80, "residential": 30}, "more than 100"),
    ({"energy": "ten"}, "must be a number"),
    ({"energy": float("nan")}, "must be a number"),
    ({"energy": -150}, "outside"),
    ({"energy": -5}, "at least one source"),
    ({}, "no shares|no sectors"),
    ({"": 5}, "non-empty"),
])
def test_bad_shares_are_refused(spec, match):
    with pytest.raises(ValueError, match=match):
        load_shares(spec, "country")


@pytest.mark.parametrize("spec, match", [(True, "got True"), ([10], "cannot use list")])
def test_wrong_kinds_of_input_are_refused(spec, match):
    with pytest.raises(TypeError, match=match):
        load_shares(spec, "country")


def test_small_negative_shares_are_allowed():
    s = load_shares({"energy": 10.0, "residential_other": -0.4}, "country")   # as in McDuffie's PHL row
    assert s.at()["residential_other"] == -0.4


@pytest.mark.parametrize("text, match", [
    ("sector,share\nenergy,10\n", "needs columns"),
    ("sector,share_pct\nenergy,10\nenergy,5\n", "listed twice"),
    ("sector,share_pct\nenergy,lots\n", "line 2"),
    ("sector,year,share_pct\nenergy,2020,10\nenergy,2030,10\nresidential,2030,5\n", "same sectors"),
])
def test_bad_shares_files_are_refused(tmp_path, text, match):
    with pytest.raises(ValueError, match=match):
        load_shares(str(_csv(tmp_path, text)), "run")


def test_missing_file_is_refused():
    with pytest.raises(FileNotFoundError, match="not found"):
        load_shares("no/such/shares.csv", "run")


def test_layer_name_is_checked():
    with pytest.raises(ValueError, match="layer"):
        SourceShares(by_year={None: {"energy": 10.0}}, layer="user", source="x")
