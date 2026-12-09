"""The source-by-source change in outdoor PM2.5 from CLEWS emissions (oglink/air_quality.py)."""

from __future__ import annotations

import pandas as pd
import pytest

from oglink import air_quality as aq
from oglink import parameters
from oglink.pm25_shares import apply_layer, default_shares

PHL = default_shares("Philippines")
RULES = parameters.load_defaults()["pm25_tech_sectors"]["value"]
YEARS = list(range(2025, 2035))


def _case(path, emissions: dict):
    """A CLEWS csv dir whose AnnualTechnologyEmission has ``{tech: value}`` (or ``{tech: {year: v}}``)."""
    path.mkdir(parents=True)
    rows = []
    for tech, v in emissions.items():
        for y in YEARS:
            rows.append(["RE1", tech, "PM2_5", y, v[y] if isinstance(v, dict) else v])
    pd.DataFrame(rows, columns=["r", "t", "e", "y", "AnnualTechnologyEmission"]).to_csv(
        path / "AnnualTechnologyEmission.csv", index=False)
    return str(path)


def _run(tmp_path, base, reform, shares=PHL, rules=RULES, **kw):
    return aq.air_quality_change(_case(tmp_path / "b", base), _case(tmp_path / "r", reform), shares, rules,
                                 years=YEARS, **kw)


def test_switching_coal_power_off_removes_exactly_its_share(tmp_path):
    # the "switch a source off" check: no coal power in the reform -> the air loses coal power's share
    res = _run(tmp_path, {"PHL_POW_PP_COAL": 10.0, "PHL_TRA_CAR_LIQ": 5.0},
               {"PHL_POW_PP_COAL": 0.0, "PHL_TRA_CAR_LIQ": 5.0})
    assert res["air_change"] == pytest.approx(-PHL.at()["energy_coal"] / 100)


def test_each_sector_moves_by_its_own_change_weighted_by_its_share(tmp_path):
    res = _run(tmp_path, {"PHL_POW_PP_COAL": 10.0, "PHL_TRA_CAR_LIQ": 10.0, "PHL_HOU_COOK_BIOM": 10.0},
               {"PHL_POW_PP_COAL": 5.0, "PHL_TRA_CAR_LIQ": 9.0, "PHL_HOU_COOK_BIOM": 10.0})
    w = PHL.at()
    assert res["air_change"] == pytest.approx(-0.5 * w["energy_coal"] / 100 - 0.1 * w["road_transport"] / 100)
    assert res["by_sector"]["residential_biofuel"]["emissions_change"] == 0.0
    assert res["by_sector"]["windblown_dust"]["modelled_by_clews"] is False      # not in CLEWS: unchanged


def test_emission_factor_scale_cancels(tmp_path):
    a = _run(tmp_path / "x", {"PHL_POW_PP_COAL": 10.0}, {"PHL_POW_PP_COAL": 6.0})
    b = _run(tmp_path / "y", {"PHL_POW_PP_COAL": 1000.0}, {"PHL_POW_PP_COAL": 600.0})   # 100x the factor
    assert a["air_change"] == pytest.approx(b["air_change"])


def test_rules_anchor_on_the_sector_code(tmp_path):
    # a fishing technology whose code contains _PRO_ is fishing, not fuel production
    res = _run(tmp_path, {"PHL_FSH_PRO_LIQ": 10.0, "PHL_PRO_EXTR_COAL": 10.0},
               {"PHL_FSH_PRO_LIQ": 10.0, "PHL_PRO_EXTR_COAL": 10.0})
    assert res["assignment"] == {"PHL_FSH_PRO_LIQ": "other_combustion", "PHL_PRO_EXTR_COAL": "energy_coal"}
    assert aq.unprefixed("PHL_POW_PP_COAL") == "POW_PP_COAL" and aq.unprefixed("LNDFOR") == "LNDFOR"


def test_unassigned_emitters_stop_the_run_with_their_names(tmp_path):
    with pytest.raises(ValueError, match="match no rule.*PHL_XYZ_THING"):
        _run(tmp_path, {"PHL_XYZ_THING": 10.0, "PHL_POW_PP_COAL": 1.0}, {"PHL_XYZ_THING": 5.0, "PHL_POW_PP_COAL": 1.0})


def test_non_emitting_technologies_need_no_rule(tmp_path):
    res = _run(tmp_path, {"PHL_POW_PP_COAL": 10.0, "LNDFOR": 0.0}, {"PHL_POW_PP_COAL": 8.0, "LNDFOR": 0.0})
    assert "LNDFOR" not in res["assignment"]


def test_none_leaves_a_technology_out_on_purpose(tmp_path):
    rules = [["XYZ_*", "none"], *RULES]
    res = _run(tmp_path, {"PHL_XYZ_THING": 10.0, "PHL_POW_PP_COAL": 10.0},
               {"PHL_XYZ_THING": 0.0, "PHL_POW_PP_COAL": 10.0}, rules=rules)
    assert res["left_out"] == ["PHL_XYZ_THING"] and res["air_change"] == 0.0


def test_a_group_target_moves_all_its_sectors(tmp_path):
    rules = [["TRA_*", "transport"], *RULES]
    res = _run(tmp_path, {"PHL_TRA_SHIP_LIQ": 10.0}, {"PHL_TRA_SHIP_LIQ": 5.0}, rules=rules)
    w = PHL.at()
    assert res["air_change"] == pytest.approx(-0.5 * (w["road_transport"] + w["nonroad_transport"]) / 100)


def test_thinly_represented_sectors_count_as_unchanged(tmp_path):
    # one tiny gas plant must not stand in for all non-coal power
    base = {"PHL_POW_PP_COAL": 100.0, "PHL_POW_PP_NGCC": 0.1}
    reform = {"PHL_POW_PP_COAL": 100.0, "PHL_POW_PP_NGCC": 0.0}
    res = _run(tmp_path, base, reform)
    assert res["air_change"] == 0.0 and "energy_noncoal" in res["too_thin_in_clews"]
    res = _run(tmp_path / "t0", base, reform, min_clews_share_pct=0.0)            # threshold off
    assert res["air_change"] == pytest.approx(-PHL.at()["energy_noncoal"] / 100)


def test_single_number_uses_clews_total(tmp_path):
    shares = apply_layer(PHL, 30.0, "run", "test")
    res = _run(tmp_path, {"PHL_POW_PP_COAL": 10.0, "PHL_HOU_COOK_COAL": 30.0},
               {"PHL_POW_PP_COAL": 0.0, "PHL_HOU_COOK_COAL": 30.0}, shares=shares)
    assert res["air_change"] == pytest.approx(0.30 * -10 / 40)


def test_rule_targets_must_exist_in_the_shares(tmp_path):
    shares = apply_layer(PHL, {"power": 10.0}, "run", "test", replace=True)   # own sector names
    with pytest.raises(ValueError, match="not sectors"):
        _run(tmp_path, {"PHL_POW_PP_COAL": 10.0}, {"PHL_POW_PP_COAL": 5.0}, shares=shares)
    res = _run(tmp_path / "ok", {"PHL_POW_PP_COAL": 10.0}, {"PHL_POW_PP_COAL": 5.0}, shares=shares,
               rules=[["POW_*", "power"]])
    assert res["air_change"] == pytest.approx(-0.05)


def test_a_new_source_with_no_base_emissions_is_reported_not_scaled(tmp_path):
    base = {"PHL_POW_PP_COAL": 10.0, "PHL_TRA_CAR_LIQ": 10.0, "PHL_TRA_SHIP_LIQ": 0.0}
    reform = {"PHL_POW_PP_COAL": 10.0, "PHL_TRA_CAR_LIQ": 10.0, "PHL_TRA_SHIP_LIQ": 3.0}
    res = _run(tmp_path, base, reform, min_clews_share_pct=0.0)
    assert res["new_sources_ignored"] == ["nonroad_transport"]


def test_years_outside_the_window_do_not_count(tmp_path):
    path_b = {"PHL_POW_PP_COAL": dict.fromkeys(YEARS, 10.0)}
    path_r = {"PHL_POW_PP_COAL": {y: (5.0 if y >= 2030 else 10.0) for y in YEARS}}
    res = _run(tmp_path, path_b, path_r)
    assert res["air_change"] == pytest.approx(0.5 * -0.5 * PHL.at()["energy_coal"] / 100)
