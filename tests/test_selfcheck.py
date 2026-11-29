"""The built-in self-check `qm-etdac-test` (step 6.6).

The self-check carries its own copy of a hand-computed sample, because tests/ is not
installed. These tests make sure that copy cannot drift: it must equal Case B of
test_handcomputed.py, and the frozen notebook reference must compute the same answer.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import notebook_reference as nb
from conftest import OSC_INDEX, POP_INDEX, frame_from_csv
from qm_etdac_calculator import __version__, selfcheck
from qm_etdac_calculator.cli import run_qm_etdac_test
from qm_etdac_calculator.etdac_operations import Operations
from test_handcomputed import CASE_B


def test_selfcheck_passes() -> None:
    assert selfcheck.run_selfcheck() == []


def test_the_built_in_sample_is_case_b_of_the_hand_computed_tests() -> None:
    assert selfcheck.CORE_CSV.strip() == CASE_B["core"].strip()
    assert selfcheck.VIRT_CSV.strip() == CASE_B["virt"].strip()
    assert selfcheck.OSC_CSV.strip() == CASE_B["osc"].strip()


def test_the_built_in_answer_agrees_with_the_notebook_reference() -> None:
    """An independent oracle: the published notebook's own functions compute the same matrix."""
    key = "s1"
    core = {key: frame_from_csv(CASE_B["core"], POP_INDEX)}
    virt = {key: frame_from_csv(CASE_B["virt"], POP_INDEX)}
    osc = {key: frame_from_csv(CASE_B["osc"], OSC_INDEX)}
    notebook = nb.format_heatmaps(nb.heatmap_ETDAC(nb.remove_noncontrb(core), virt, osc))[key]
    for (core_atom, virtual_atom), value in selfcheck.EXPECTED.items():
        assert notebook.loc[core_atom, virtual_atom] == pytest.approx(value, rel=1e-12)


@pytest.fixture
def broken_calculation(monkeypatch: pytest.MonkeyPatch) -> None:
    """A wrong calculation, as if the division by 100 of step 1 were forgotten (ADR 0002)."""
    original = Operations.etdac_batch

    def wrong(self: Operations, core: dict, virt: dict, etrans: dict) -> dict[str, pd.DataFrame]:
        return {key: matrix * 100 for key, matrix in original(self, core, virt, etrans).items()}

    monkeypatch.setattr(Operations, "etdac_batch", wrong)


def test_selfcheck_detects_a_wrong_calculation(broken_calculation: None) -> None:
    problems = selfcheck.run_selfcheck()
    assert len(problems) == 4  # every element of the 2 x 2 matrix
    assert problems[0].startswith("E[1,0] = 21.0")


def test_qm_etdac_test_reports_success(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_qm_etdac_test() == 0
    out = capsys.readouterr().out
    assert f"qm_etdac_calculator {__version__}: self-check passed" in out


def test_qm_etdac_test_reports_a_failure(broken_calculation: None, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_qm_etdac_test() == 1
    err = capsys.readouterr().err
    assert "self-check FAILED" in err
    assert "E[1,0] = 21.0, expected 0.21" in err


def test_expected_matrix_is_the_pencil_and_paper_answer() -> None:
    """Pinned here as well, so a change of the built-in answer shows up in review."""
    labels = sorted(selfcheck.EXPECTED)
    values = np.array([selfcheck.EXPECTED[key] for key in labels])
    assert labels == [(1, 0), (1, 1), (2, 0), (2, 1)]
    np.testing.assert_allclose(values, [0.21, 0.21, 0.14, 0.14], rtol=1e-12)
