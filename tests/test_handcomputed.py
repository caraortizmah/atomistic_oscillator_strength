"""Layer 1: tiny cases whose expected ETDAC matrix can be checked with pencil and paper.

The ETDAC matrix of one sample (ADR 0002):

    step 1:  T[a, v] = sum_c  core_pop[a, c] * osc[v, c] / 100   over core MOs c shared by both
    step 2:  E[a, b] = sum_v  T[a, v] * virt_pop[b, v]           over virtual MOs v shared by both

a = core atom, b = virtual atom. Populations are in percent; only step 1 is divided by 100.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
import pytest

from conftest import OSC_INDEX, POP_INDEX, frame_from_csv
from qm_etdac_calculator.errors import InputError
from qm_etdac_calculator.etdac_operations import Operations, etdac_matrix, nonzero_mo_matrix, remove_noncontrb


def _batch(core: str, virt: str, osc: str, **options: bool) -> pd.DataFrame:
    result = Operations(**options).etdac_batch(
        {"s1": frame_from_csv(core, POP_INDEX)},
        {"s1": frame_from_csv(virt, POP_INDEX)},
        {"s1": frame_from_csv(osc, OSC_INDEX)},
    )
    assert list(result) == ["s1"]
    return result["s1"]


# Case A: one core MO, one virtual MO.
#   T = [60*0.5/100, 40*0.5/100] = [0.30, 0.20]
#   E = [[0.30*0.3, 0.30*0.7], [0.20*0.3, 0.20*0.7]]
CASE_A = dict(
    core="""
num-1,sym,lvl,7
1,C,s,60.0
2,C,s,40.0
""",
    osc="""
virt\\core,7
92,0.5
""",
    virt="""
num-1,sym,lvl,92
0,atom,lvlMO,0.3
1,atom,lvlMO,0.7
""",
)

# Case B: the quirks of real data.
#   core MO 8 is all zero          -> removed by the core trimming (no numeric effect)
#   core MO 9 has no transitions   -> not in osc, contributes nothing
#   virtual MO 95 is all zero      -> kept (virtual matrix is never trimmed), contributes 0
#   T(atom 1) = [60*0.5, 60*0.2, 60*0.4]/100 = [0.30, 0.12, 0.24]   for v = 92, 93, 95
#   T(atom 2) = [40*0.5, 40*0.2, 40*0.4]/100 = [0.20, 0.08, 0.16]
#   E[1,0] = 0.30*0.3 + 0.12*1.0 + 0.24*0 = 0.21     E[1,1] = 0.30*0.7 = 0.21
#   E[2,0] = 0.20*0.3 + 0.08*1.0 + 0.16*0 = 0.14     E[2,1] = 0.20*0.7 = 0.14
CASE_B = dict(
    core="""
num-1,sym,lvl,7,8,9
1,C,s,60.0,0.0,20.0
2,C,s,40.0,0.0,80.0
""",
    osc="""
virt\\core,7,8
92,0.5,0.9
93,0.2,0.0
95,0.4,0.0
""",
    virt="""
num-1,sym,lvl,92,93,95
0,atom,lvlMO,0.3,1.0,0.0
1,atom,lvlMO,0.7,0.0,0.0
""",
)


def test_case_a_single_transition() -> None:
    result = _batch(**CASE_A)
    assert result.index.name == "core-atom"
    assert result.columns.name == "virtual-atom"
    assert list(result.index) == [1, 2]
    assert [int(c) for c in result.columns] == [0, 1]
    np.testing.assert_allclose(result.to_numpy(dtype=float), [[0.09, 0.21], [0.06, 0.14]], rtol=1e-12)


def test_case_b_zero_columns_and_unshared_labels() -> None:
    result = _batch(**CASE_B)
    np.testing.assert_allclose(result.to_numpy(dtype=float), [[0.21, 0.21], [0.14, 0.14]], rtol=1e-12)


def test_rows_are_sorted_by_core_atom() -> None:
    """Case A with the core atoms listed in reverse order: output rows still come out 1, 2."""
    reversed_core = """
num-1,sym,lvl,7
2,C,s,40.0
1,C,s,60.0
"""
    result = _batch(core=reversed_core, virt=CASE_A["virt"], osc=CASE_A["osc"])
    assert list(result.index) == [1, 2]
    np.testing.assert_allclose(result.to_numpy(dtype=float), [[0.09, 0.21], [0.06, 0.14]], rtol=1e-12)


def test_core_trimming_is_a_safeguard_without_numeric_effect() -> None:
    """ADR 0002: trimming all-zero core MO columns must not change the result."""
    trimmed = _batch(**CASE_B)
    untrimmed = _batch(**CASE_B, trim_core=False)
    np.testing.assert_allclose(trimmed.to_numpy(dtype=float), untrimmed.to_numpy(dtype=float), rtol=0, atol=0)


def test_default_options_trim_core() -> None:
    assert Operations().trim_core is True


def test_nonzero_mo_matrix_removes_only_all_zero_columns() -> None:
    """Pins the documented limit (ADR 0002): an all-NaN column is NOT removed."""
    df = frame_from_csv(
        """
num-1,sym,lvl,7,8,9,10
1,C,s,0.0,,,50.0
2,C,s,0.0,,0.0,50.0
""",
        POP_INDEX,
    )
    assert list(nonzero_mo_matrix(df).columns) == ["sym", "lvl", "8", "9", "10"]


def test_remove_noncontrb_applies_to_every_sample() -> None:
    df = frame_from_csv(CASE_B["core"], POP_INDEX)
    trimmed = remove_noncontrb({"x": df, "y": df})
    assert list(trimmed) == ["x", "y"]
    assert all(list(t.columns) == ["sym", "lvl", "7", "9"] for t in trimmed.values())


def test_inputs_are_not_modified() -> None:
    """The notebook's ts_psb_acore_bvirt changes its input's index in place; the package must not."""
    core = {"s1": frame_from_csv(CASE_B["core"], POP_INDEX)}
    virt = {"s1": frame_from_csv(CASE_B["virt"], POP_INDEX)}
    osc = {"s1": frame_from_csv(CASE_B["osc"], OSC_INDEX)}
    inputs = (("core", core), ("virt", virt), ("osc", osc))
    before = {name: {k: v.copy(deep=True) for k, v in d.items()} for name, d in inputs}
    Operations().etdac_batch(core, virt, osc)
    for name, d in (("core", core), ("virt", virt), ("osc", osc)):
        pd.testing.assert_frame_equal(d["s1"], before[name]["s1"], check_exact=True, obj=name)


def test_etdac_matrix_can_return_the_transition_matrix() -> None:
    """Case A, step 1 alone: T = [[60*0.5/100], [40*0.5/100]] = [[0.30], [0.20]] (virtual MO 92)."""
    core = frame_from_csv(CASE_A["core"], POP_INDEX).drop(columns=["sym", "lvl"])
    virt = frame_from_csv(CASE_A["virt"], POP_INDEX).drop(columns=["sym", "lvl"])
    osc = frame_from_csv(CASE_A["osc"], OSC_INDEX)
    transition, etdac = etdac_matrix(core, virt, osc, return_transition=True)
    assert list(transition.columns) == ["92"]
    np.testing.assert_allclose(transition.to_numpy(dtype=float), [[0.30], [0.20]], rtol=1e-12)
    np.testing.assert_allclose(etdac.to_numpy(dtype=float), [[0.09, 0.21], [0.06, 0.14]], rtol=1e-12)


# --- logging (step 5b): what the calculation reports ----------------------------------


def _messages(caplog: pytest.LogCaptureFixture, level: int) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == level and r.name.startswith("qm_etdac_calculator")]


def test_trimming_is_reported_at_debug(caplog: pytest.LogCaptureFixture) -> None:
    """Case B: core MO 8 is all zero and removed; the report names the sample and the MO."""
    caplog.set_level(logging.DEBUG, logger="qm_etdac_calculator")
    _batch(**CASE_B)
    assert _messages(caplog, logging.DEBUG) == ["'s1': removed non-contributing core MOs ['8']"]


def test_nothing_is_reported_when_nothing_is_trimmed(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="qm_etdac_calculator")
    _batch(**CASE_A)
    assert _messages(caplog, logging.DEBUG) == []


def test_no_trimming_report_when_trimming_is_off(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="qm_etdac_calculator")
    _batch(**CASE_B, trim_core=False)
    assert _messages(caplog, logging.DEBUG) == []


def test_summary_is_reported_at_info(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="qm_etdac_calculator")
    _batch(**CASE_A)
    assert _messages(caplog, logging.INFO) == ["ETDAC calculated for 1 sample(s)"]


# --- the same samples in all three inputs (step 5d, ADR 0005) -------------------------


def _frames(hashes: list[str], case: dict[str, str]) -> tuple[dict, dict, dict]:
    core = {h: frame_from_csv(case["core"], POP_INDEX) for h in hashes}
    virt = {h: frame_from_csv(case["virt"], POP_INDEX) for h in hashes}
    osc = {h: frame_from_csv(case["osc"], OSC_INDEX) for h in hashes}
    return core, virt, osc


def test_sample_missing_from_the_virtual_input_is_an_error_not_a_silent_drop() -> None:
    core, virt, osc = _frames(["f10", "f11"], CASE_A)
    del virt["f11"]  # before step 5d this sample silently disappeared from the results
    with pytest.raises(InputError, match="hash 'f11' is missing from: virtual-MO populations"):
        Operations().etdac_batch(core, virt, osc)


def test_sample_missing_from_the_core_input_is_an_error_not_a_key_error() -> None:
    core, virt, osc = _frames(["f10", "f11"], CASE_A)
    del core["f10"]
    with pytest.raises(InputError, match="hash 'f10' is missing from: core-MO populations"):
        Operations().etdac_batch(core, virt, osc)


def test_samples_in_different_orders_are_paired_by_hash() -> None:
    core, virt, osc = _frames(["f10", "f11"], CASE_A)
    virt = {"f11": virt["f11"], "f10": virt["f10"]}
    result = Operations().etdac_batch(core, virt, osc)
    assert list(result) == ["f11", "f10"]  # order of the virtual input, as in the notebook
