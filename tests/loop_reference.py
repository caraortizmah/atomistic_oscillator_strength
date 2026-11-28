"""
Frozen copy of the loop version of etdac_matrix (the package before step 7, the vectorised calculation).

Copied verbatim in step 7 from src/qm_etdac_calculator/etdac_operations.py as committed at the
end of step 6b. The loop adds the contribution of one MO at a time, in MO order; the vectorised
version adds the same terms with matrix products, in another order, so the two can differ in
the last bits of a double (floating-point addition is not associative). tests/test_vectorised.py
compares them with a tight tolerance. Do not edit (same rule as notebook_reference.py, ADR 0002).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def etdac_matrix(
    core_pop: pd.DataFrame,
    virt_pop: pd.DataFrame,
    osc_strength: pd.DataFrame,
    return_transition: bool = False,
) -> pd.DataFrame | tuple[pd.DataFrame, pd.DataFrame]:
    """
    ETDAC matrix of one sample (formerly ts_psb_acore_bvirt in the notebook).

    Args:
        core_pop: core-MO populations (%), rows = core atoms, columns = core MO labels.
            Numeric columns only (no sym / lvl).
        virt_pop: virtual-MO populations (%), rows = virtual atoms, columns = virtual MO
            labels. Numeric columns only (no sym / lvl).
        osc_strength: oscillator strengths, rows = virtual MO labels, columns = core MO
            labels (the "virt\\core" files).
        return_transition: also return the intermediate matrix of step 1 (formerly the
            notebook option atm_to_virtmo).
    Returns:
        The ETDAC matrix, rows = core atoms, columns = virtual atoms. With
        return_transition=True: (transition, etdac), where transition has rows = core
        atoms and columns = virtual MO labels.

    Products run only over the MO labels both matrices share. Labels present in only one
    matrix contribute nothing, explicitly (no try/except). The inputs are not modified.
    """
    osc = osc_strength.copy()
    osc.index = osc.index.astype(str)  # virtual MO labels: integers in the index, strings in headers

    # step 1: core atoms x virtual MOs, summed over the shared core MOs, then / 100
    shared_core_mos = [mo for mo in osc.columns if mo in core_pop.columns]
    transition = pd.DataFrame(0.0, index=core_pop.index, columns=osc.index)
    for mo in shared_core_mos:
        transition += np.outer(core_pop[mo].to_numpy(dtype=float), osc[mo].to_numpy(dtype=float))
    transition = transition / 100

    # step 2: core atoms x virtual atoms, summed over the shared virtual MOs (no / 100)
    shared_virt_mos = [mo for mo in transition.columns if mo in virt_pop.columns]
    etdac = pd.DataFrame(0.0, index=core_pop.index, columns=virt_pop.index)
    for mo in shared_virt_mos:
        etdac += np.outer(transition[mo].to_numpy(dtype=float), virt_pop[mo].to_numpy(dtype=float))

    if return_transition:
        return transition, etdac
    return etdac
