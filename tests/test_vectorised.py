"""The vectorised etdac_matrix (step 7) against the loop version it replaced (tests/loop_reference.py).

Both add the same terms, in a different order, so they may differ in the last bits of a double.
Measured on the 52 Phe-Tyr samples: at most 4.9e-16 relative (4 units in the last place). The
tolerances here are far tighter than the 1e-12 of the golden tests, so any real change of the
calculation fails, while rounding does not.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import loop_reference
from conftest import OSC_INDEX, POP_INDEX
from qm_etdac_calculator import Controler, default_data_root
from qm_etdac_calculator.etdac_operations import TEXT_COLUMNS, etdac_matrix, remove_noncontrb

PHE_TYR_RTOL = 1e-14  # 20 x the measured 4.9e-16, 100 x stricter than the golden tests
LARGE_RTOL = 1e-13  # longer sums round a little more (measured 3.5e-15 for 500 atoms)


def _assert_same(vectorised: pd.DataFrame, loop: pd.DataFrame, rtol: float) -> None:
    assert list(vectorised.index) == list(loop.index)
    assert list(vectorised.columns) == list(loop.columns)
    np.testing.assert_allclose(vectorised.to_numpy(dtype=float), loop.to_numpy(dtype=float), rtol=rtol, atol=0)


def test_vectorised_equals_the_loop_on_the_phe_tyr_samples(phe_tyr_dir: Path) -> None:
    reader = Controler(default_data_root(phe_tyr_dir))
    core = remove_noncontrb(reader.load_dict_data(phe_tyr_dir / "resA_MOcore_list.log", POP_INDEX))
    virt = reader.load_dict_data(phe_tyr_dir / "resB_MOvirt_list.log", POP_INDEX)
    osc = reader.load_dict_data(phe_tyr_dir / "corevirt_fosce_AB_list.log", OSC_INDEX)
    assert len(core) == 52
    for key in core:
        args = (core[key].drop(columns=TEXT_COLUMNS), virt[key].drop(columns=TEXT_COLUMNS), osc[key])
        transition, etdac = etdac_matrix(*args, return_transition=True)
        loop_transition, loop_etdac = loop_reference.etdac_matrix(*args, return_transition=True)
        _assert_same(transition, loop_transition, PHE_TYR_RTOL)
        _assert_same(etdac, loop_etdac, PHE_TYR_RTOL)


def test_vectorised_equals_the_loop_on_a_large_system_with_unshared_mos() -> None:
    """500 atoms, 200 core MOs, 650 virtual MOs (seeded random). Some MOs are not shared, on purpose:
    core MOs without transitions and virtual MOs missing from the population file must add nothing,
    and every virtual MO and virtual atom must still be a column of the result."""
    rng = np.random.default_rng(7)
    n_atoms, n_core_atoms, n_core_mos, n_virt_mos = 500, 200, 200, 650
    core_mos = [str(i) for i in range(n_core_mos)]
    virt_mos = list(range(1000, 1000 + n_virt_mos))
    core = pd.DataFrame(rng.random((n_core_atoms, n_core_mos)) * 100, index=range(n_core_atoms), columns=core_mos)
    osc = pd.DataFrame(rng.random((n_virt_mos, n_core_mos - 20)), index=virt_mos, columns=core_mos[20:])
    virt = pd.DataFrame(
        rng.random((n_atoms, n_virt_mos - 50)) * 10, index=range(n_atoms), columns=[str(m) for m in virt_mos[50:]]
    )
    transition, etdac = etdac_matrix(core, virt, osc, return_transition=True)
    loop_transition, loop_etdac = loop_reference.etdac_matrix(core, virt, osc, return_transition=True)
    _assert_same(transition, loop_transition, LARGE_RTOL)
    _assert_same(etdac, loop_etdac, LARGE_RTOL)
    assert etdac.shape == (n_core_atoms, n_atoms)
