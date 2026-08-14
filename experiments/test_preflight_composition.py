#!/usr/bin/env python3
"""Acceptance tests for preflight_composition.py on synthetic minimal cases.

Cases (all one tech NUKE, one UDC equality TARGET with multiplier -1, years
2030-2036, targets 1.2 @ 2032 and 2.4 @ 2035, vacuous rows elsewhere):

  tight_gap      — envelopes open before 2032, near-closed 2033-2035 (0.1/yr).
                   The v18 bug shape: 2032 attainable, 2032->2035 spacing is not.
                   MUST flag exactly one PATH error.
  opened_prefix  — same, but someone "fixed" it by opening pre-2032 even wider.
                   The equality PIN at 2032 makes pre-2032 irrelevant; a naive
                   running-maximum check goes quiet here. MUST still flag the
                   2032->2035 transition.
  feasible       — envelopes open 2033-2035 (1.0/yr, total 3.0 >= 1.2 needed).
                   MUST report zero errors.
  vacuous_rhs    — nonzero RHS in a year where every multiplier is zero.
                   MUST flag the vacuous-row error.

Run: python3 test_preflight_composition.py   (exit 0 = all pass)
"""
import json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
YEARS = [str(y) for y in range(2030, 2037)]


def build_case(root, name, tamaxci_by_year, ucc_extra=None):
    d = Path(root) / name
    d.mkdir()
    yrs0 = {y: 0 for y in YEARS}
    gendata = {
        "osy-casename": name,
        "osy-years": [int(y) for y in YEARS],
        "osy-scenarios": [{"ScenarioId": "SC_0", "Scenario": "BASE"},
                          {"ScenarioId": "SC_re", "Scenario": "RE"}],
        "osy-tech": [{"TechId": "T_NUKE", "Tech": "NUKE"}],
        "osy-constraints": [{"ConId": "CO_t", "Con": "TARGET", "Tag": 1, "CM": ["T_NUKE"]}],
    }
    json.dump(gendata, open(d / "genData.json", "w"))
    ucc_years = dict(yrs0)
    ucc_years.update({"2032": -1.2, "2035": -2.4})
    ucc_years.update(ucc_extra or {})
    json.dump({"UCC": {"SC_0": [], "SC_re": [dict(ConId="CO_t", **ucc_years)]}},
              open(d / "RYCn.json", "w"))
    ccm_years = dict(yrs0)
    ccm_years.update({"2032": -1, "2035": -1})
    json.dump({"CCM": {"SC_re": [dict(TechId="T_NUKE", ConId="CO_t", **ccm_years)]},
               "CNCM": {}, "CAM": {}}, open(d / "RYTCn.json", "w"))
    json.dump({"RC": {"SC_0": [dict(TechId="T_NUKE", **yrs0)]},
               "TAMaxCI": {"SC_0": [dict(TechId="T_NUKE", **tamaxci_by_year)]},
               "TAMinCI": {}, "TAMaxC": {}, "TAMinC": {}, "TAU": {}, "TAL": {}},
              open(d / "RYT.json", "w"))
    return d


def run(case_dir):
    r = subprocess.run([sys.executable, str(HERE / "preflight_composition.py"),
                        str(case_dir), "BASE", "RE"], capture_output=True, text=True)
    return r.returncode, r.stdout


def main():
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        # v18 bug shape: open early, near-closed 2033-2035
        tight = {y: 0 for y in YEARS}
        tight.update({"2030": 999999, "2031": 999999, "2032": 999999,
                      "2033": 0.1, "2034": 0.1, "2035": 0.1})
        rc, out = run(build_case(tmp, "tight_gap", tight))
        if rc != 2 or out.count("PATH UNREACHABLE") != 1 or "2032" not in out:
            failures.append(("tight_gap", out))

        # "fixed" by opening the prefix even wider — pin makes it irrelevant
        rc, out = run(build_case(tmp, "opened_prefix", dict(tight, **{"2030": 999999})))
        if rc != 2 or out.count("PATH UNREACHABLE") != 1:
            failures.append(("opened_prefix", out))

        # genuinely feasible spacing
        feas = {y: 0 for y in YEARS}
        feas.update({"2030": 999999, "2031": 999999, "2032": 999999,
                     "2033": 1.0, "2034": 1.0, "2035": 1.0})
        rc, out = run(build_case(tmp, "feasible", feas))
        if rc != 0:
            failures.append(("feasible", out))

        # nonzero RHS on an all-zero-multiplier year
        rc, out = run(build_case(tmp, "vacuous_rhs", feas, ucc_extra={"2033": -0.5}))
        if rc != 2 or "VACUOUS ROW" not in out:
            failures.append(("vacuous_rhs", out))

    if failures:
        for name, out in failures:
            print(f"FAIL {name}:\n{out}")
        return 1
    print("all 4 acceptance cases pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
