"""Post-analysis terms (step 6b.2): etdac_terms splits each ETDAC matrix by fragments and atom groups.

"X->Y" sums the ETDAC elements whose core atom (row) is in X and whose virtual atom (column)
is in Y. Oracles: a hand-computed 4 x 4 case, and the notebook's own loop (frozen copy in
editprinter_reference.py) on the 52 Phe-Tyr reference results.
"""

from __future__ import annotations

from types import MappingProxyType

import numpy as np
import pandas as pd
import pytest

import editprinter_reference as ref
from conftest import REFERENCE_H5, read_etdac_h5
from qm_etdac_calculator.config import AtomConfig, Fragment, read_atom_config
from qm_etdac_calculator.etdac_editprinter import etdac_terms, fragment_sum

# Hand-computed case: core atoms 0-3 (rows) x virtual atoms 0-3 (columns).
#   fragments A = atoms 0-1, B = atoms 2-3; groups g1 = [1], g2 = [2]
#   A->A = 1+2+5+6 = 14      A->B = 3+4+7+8 = 22
#   B->A = 9+10+13+14 = 46   B->B = 11+12+15+16 = 54
#   inter = 22+46 = 68, intra = 14+54 = 68, total = 136
#   g1->g2 = M[1,2] = 7, g2->g1 = M[2,1] = 10, g1<->g2 = 17
MATRIX = pd.DataFrame(
    [[1.0, 2.0, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0], [9.0, 10.0, 11.0, 12.0], [13.0, 14.0, 15.0, 16.0]],
    index=pd.Index([0, 1, 2, 3], name="core-atom"),
    columns=pd.Index([0, 1, 2, 3], name="virtual-atom"),
)
CONFIG = AtomConfig(
    fragments=(Fragment("A", 0, 1), Fragment("B", 2, 3)),
    groups=MappingProxyType({"g1": (1,), "g2": (2,)}),
    pairs=(("g1", "g2"),),
)


def test_hand_computed_terms() -> None:
    terms = etdac_terms({"s1": MATRIX}, CONFIG)
    expected = {
        "A->B": 22.0, "B->A": 46.0, "A->A": 14.0, "B->B": 54.0,
        "inter": 68.0, "intra": 68.0, "total": 136.0,
        "g1->g2": 7.0, "g2->g1": 10.0, "g1<->g2": 17.0,
    }  # fmt: skip
    assert list(terms.columns) == list(expected)
    assert terms.index.name == "hash" and list(terms.index) == ["s1"]
    assert terms.loc["s1"].to_dict() == expected


def test_intra_is_within_the_fragments_not_the_rest_of_the_total() -> None:
    """Fragments need not cover every atom: here atom 2 is in neither (A = 0-1, B = 3).

    A->B = 4+8 = 12, B->A = 13+14 = 27, A->A = 14, B->B = 16
    inter = 39, intra = 30 (not total - inter = 97), total = 136
    """
    config = AtomConfig(fragments=(Fragment("A", 0, 1), Fragment("B", 3, 3)), groups=MappingProxyType({}), pairs=())
    terms = etdac_terms({"s1": MATRIX}, config).loc["s1"]
    assert (terms["inter"], terms["intra"], terms["total"]) == (39.0, 30.0, 136.0)


def test_without_pairs_only_the_fragment_terms_are_reported() -> None:
    config = AtomConfig(fragments=CONFIG.fragments, groups=MappingProxyType({}), pairs=())
    expected = ["A->B", "B->A", "A->A", "B->B", "inter", "intra", "total"]
    assert list(etdac_terms({"s1": MATRIX}, config).columns) == expected


def test_atoms_missing_from_a_matrix_contribute_nothing() -> None:
    """Groups may name atoms without core MOs in a sample (e.g. hydrogens): they add 0."""
    assert fragment_sum(MATRIX, (1, 99), (2, 98)) == 7.0
    assert fragment_sum(MATRIX, (99,), range(0, 4)) == 0.0


def test_fragment_ranges_include_both_ends() -> None:
    assert fragment_sum(MATRIX, range(0, 1 + 1), range(2, 3 + 1)) == 22.0


@pytest.mark.golden
def test_phe_tyr_terms_equal_the_notebook(phe_tyr_dir) -> None:  # type: ignore[no-untyped-def]
    """All 52 Phe-Tyr samples: same terms as the notebook's loop, also with its scaling for plots."""
    etdac = read_etdac_h5(REFERENCE_H5)
    terms = etdac_terms(etdac, read_atom_config(phe_tyr_dir / "atom_groups.json"))
    notebook = ref.notebook_terms(etdac, 0, 22, 23, 46, 6, 11, 29, 33, 35)

    assert list(terms.index) == list(notebook["hash"])
    rows = len(terms)
    assert rows == 52

    def same(actual: pd.Series, expected: pd.Series) -> None:
        np.testing.assert_allclose(actual.to_numpy(), expected.to_numpy(), rtol=1e-12, atol=1e-15)

    same(terms["inter"], notebook["inter_fosce"])
    same(terms["intra"], notebook["intra_fosce"])
    same(terms["total"], notebook["all_fosce"])
    same(terms["PHE_ring<->TYR_ring"], notebook["abs_pi_pi"])
    scaled = terms / terms["inter"].max()  # the notebook's scaling, suggested in the docs for plots
    same(scaled["PHE_ring->TYR_ring"], notebook["FY_pi"])
    same(scaled["TYR_ring->PHE_ring"], notebook["YF_pi"])
    same(scaled["PHE_ring<->TYR_ring"], notebook["pi_pi"])
    # the two fragments cover every atom of Phe-Tyr, so inter + intra is the whole matrix
    same(terms["inter"] + terms["intra"], terms["total"])
