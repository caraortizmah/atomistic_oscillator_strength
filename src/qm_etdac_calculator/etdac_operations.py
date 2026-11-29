"""
Algebra operations for the electron transition density atomic contribution (ETDAC) matrix.

Read https://doi.org/10.1039/D4CP04615C :
"X-ray absorption spectroscopy reveals charge transfer in pi-stacked aromatic amino acids"
for the theory (eq. 5 of the paper).

For one sample (one geometry):

    step 1:  T[a, v] = sum_c  core_pop[a, c] * osc[v, c] / 100   over core MOs c in both matrices
    step 2:  E[a, b] = sum_v  T[a, v] * virt_pop[b, v]           over virtual MOs v in both matrices

a = core atom, b = virtual atom. Populations are in percent; only step 1 is divided by 100
(intentional scale choice, ADR 0002).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import cast

import pandas as pd

from .logging_setup import untrusted
from .validation import INPUT_LABELS, check_same_hashes

logger = logging.getLogger(__name__)

TEXT_COLUMNS = ["sym", "lvl"]  # non-numeric columns of the population files


def nonzero_mo_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """
    Return the MO matrix (df) without its all-zero MO columns.

    Note (ADR 0002): a column that contains NaN is NOT removed (NaN != 0 is True).
    This is a safeguard against 0/0 in later normalisations, not a guard against NaN.
    """
    return df.loc[:, (df != 0).any(axis=0)]


def remove_noncontrb(dict_data_raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """
    Drop the non-contributing (all-zero) MO columns of every sample, to avoid zero or
    NaN spreading through later operations. Uses nonzero_mo_matrix().

    Args:
        dict_data_raw: {hash: MO population matrix}; the matrices may contain zero columns.
    Returns:
        {hash: matrix without its all-zero MO columns}. The inputs are not modified.
    """
    return {key: nonzero_mo_matrix(value) for key, value in dict_data_raw.items()}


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

    # STEP 1: core atoms x virtual MOs, summed over the shared core MOs, then / 100
    shared_core_mos = [mo for mo in osc.columns if mo in core_pop.columns]
    #classic way to do the outer product of two vectors, it is not efficient for python
    #preserved for readability and to keep the same structure of the notebook:
    #transition = pd.DataFrame(0.0, index=core_pop.index, columns=osc.index)
    #for mo in shared_core_mos:
    #    transition += np.outer(core_pop[mo].to_numpy(dtype=float), osc[mo].to_numpy(dtype=float))
    #transition = transition / 100
    # vectorized style
    A = core_pop[shared_core_mos].to_numpy(dtype=float) # shape (n_core_atoms, n_shared_core_mos)
    B = osc[shared_core_mos].to_numpy(dtype=float) # shape (n_osc, n_shared_core_mos)

    transition = pd.DataFrame(
        (A @ B.T) / 100.0,
        index=core_pop.index,
        columns=osc.index, # rows of B: the virtual MOs
    )

    #  2: core atoms x virtual atoms, summed over the shared virtual MOs (no / 100)
    shared_virt_mos = [mo for mo in transition.columns if mo in virt_pop.columns]
    #classic way to do the outer product of two vectors, it is not efficient for python
    #preserved for readability and to keep the same structure of the notebook:
    #etdac = pd.DataFrame(0.0, index=core_pop.index, columns=virt_pop.index)
    #for mo in shared_virt_mos:
    #    etdac += np.outer(transition[mo].to_numpy(dtype=float), virt_pop[mo].to_numpy(dtype=float))
    C = transition[shared_virt_mos].to_numpy(dtype=float) # shape (n_core_atoms, n_shared_virt_mos)
    D = virt_pop[shared_virt_mos].to_numpy(dtype=float) # shape (n_virt_atoms, n_shared_virt_mos)

    etdac = pd.DataFrame(
        C @ D.T,
        index=core_pop.index,
        columns=virt_pop.index, # rows of D: the virtual atoms
    )
    if return_transition:
        return transition, etdac
    return etdac


@dataclass(frozen=True)
class Operations:
    """
    Calculation options (state) and the batch calculation over all samples.

    Attributes:
        trim_core: remove all-zero core MO columns before the calculation (default True).
            A technical safeguard with no effect on the result (ADR 0002).
    """

    trim_core: bool = True

    def etdac_batch(
        self,
        core: dict[str, pd.DataFrame],
        virt: dict[str, pd.DataFrame],
        etrans: dict[str, pd.DataFrame],
    ) -> dict[str, pd.DataFrame]:
        """
        ETDAC matrices of all samples (formerly heatmap_ETDAC plus formatting).

        Args:
            core: {hash: core-MO population matrix as loaded, with sym / lvl columns}.
            virt: {hash: virtual-MO population matrix as loaded, with sym / lvl columns}.
            etrans: {hash: oscillator-strength matrix as loaded}.
        Returns:
            {hash: ETDAC matrix}, in the order of the virtual-population samples; rows
            "core-atom" (sorted), columns "virtual-atom". The virtual matrix is never
            trimmed (ADR 0002).
        Raises:
            InputError: the three inputs do not contain the same samples (ADR 0005); before
                step 5d a sample missing from `virt` was silently dropped.
        """
        check_same_hashes(dict(zip(INPUT_LABELS, (core, virt, etrans))))
        if self.trim_core:
            trimmed = remove_noncontrb(core)
            for key in core:
                removed = [mo for mo in core[key].columns if mo not in trimmed[key].columns]
                if removed:
                    logger.debug("%s: removed non-contributing core MOs %s", untrusted(key), untrusted(removed))
            core = trimmed
        result: dict[str, pd.DataFrame] = {}
        for key in virt:
            matrix = cast(
                pd.DataFrame,  # return_transition=False: one frame, not a pair
                etdac_matrix(
                    core[key].drop(columns=TEXT_COLUMNS),
                    virt[key].drop(columns=TEXT_COLUMNS),
                    etrans[key],
                ),
            )
            matrix.index.name = "core-atom"
            matrix.columns.name = "virtual-atom"
            result[key] = matrix.apply(pd.to_numeric).sort_index(ascending=True)
        logger.info("ETDAC calculated for %d sample(s)", len(result))
        return result


# ---------------------------------------------------------------------------
# Further operations from the notebooks, kept unchanged as available operations.
# Not used by the package; to be reviewed at the purpose audit (step 10a). crop_heatmap_byatm
# was replaced by etdac_editprinter.fragment_sum in step 6b.2 (frozen copy in tests/editprinter_reference.py).
# ---------------------------------------------------------------------------

def selecting_atm_matrix(df, atoms_list):
    """
    it returns MO matrix (df) having just the atoms in atoms_list.
    """
    col_list = df.index.tolist() #listing index (elements from column 0)
    #dff = df.loc[:, (df != 0).any(axis=0)] #removing zero columns
    return df.loc[[i for i in atoms_list if i in col_list]] #returning just columns in the both lists intersection
#atoms_core=resa_mocore_GFG9Y_raw.index.tolist() #all C-core atoms
#[i for i in atoms_a if i in atoms_core] #atoms_a intersection atoms_core

# %%
def crop_by_loewdin_p(df,pop):
    """
    it returns MO matrix (df) having just a Loewdin MO population contribution greater than (100*pop)%.
    pop is a number between 0 and 1.
    """
    #cols = [col for col, val in df.sum()[2:].iteritems() if val > (pop*100)]
    cols = [col for col, val in df.sum()[2:].items() if val > (pop*100)]
    #iteritem() create a zip with the index_col and the values
    cols.insert(0,'lvl')
    cols.insert(0,'sym')
    #to add on the top the first two columns removed in the previous sum() evaluation
    return df[cols] #showing the fisrt two columns and those having population greater than pop*100%

# %%

# %%
def cropping_matrix(df, df1, df2):
    """
    it returns a cropped MO matrix from df using as parameters the indices in df1 and df2.
    df1 index are column names from df and df2 index are the rows from df
    """
    try:
        dff = df[df1.axes[1][2:].tolist()] #saving specific columns
    except KeyError:
        tmp_mo = [item for item in df1.axes[1][2:].tolist() if item in df.axes[1][0:].tolist()]
        #removing items in the first list that are not in the second one
        dff = df[tmp_mo]
    try:
        return dff.loc[[int(i) for i in df2.axes[1][2:].tolist()]] #returning specific rows
    except KeyError:
        tmp_mo2 = [item for item in df2.axes[1][2:].tolist() if int(item) in dff.T.axes[1][0:].tolist()]
        # dff.T to obtain the index_col as the head row
        return dff.loc[[int(i) for i in tmp_mo2]] #returning specific rows
# the first two elements in df2.axes[1] and df1.axes[1] are "sym" and "lvl", that's why I used df.axes[1][2:]
