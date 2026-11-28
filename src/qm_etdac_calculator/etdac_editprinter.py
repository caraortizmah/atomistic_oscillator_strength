"""
Post-analysis of the ETDAC matrices: transition-intensity terms between fragments and atom groups.

The ETDAC calculation covers the whole system; this module decomposes each sample's matrix
afterwards (step 6b, formerly a notebook). Read https://doi.org/10.1039/D4CP04615C for the
interpretation. "X->Y" is the sum of the ETDAC elements whose core atom (row, where the core
electron leaves) is in X and whose virtual atom (column, where it arrives) is in Y:

- fragment terms, for the two fragments A and B of the atom configuration (config.read_atom_config):
  A->B, B->A, A->A, B->B;
- inter = A->B + B->A (between the fragments); intra = A->A + B->B (within each fragment);
- total = the sum of the whole matrix; inter + intra = total when A and B include every atom;
- for each pair of atom groups (e.g. two aromatic rings): G1->G2, G2->G1 and G1<->G2 (their sum,
  the notebook's pi_pi); group terms are subsets of the fragment terms.

Atom numbers are used exactly as in the input CSV files: counted from 0 (the human atom number
minus 1). Atoms of a group or fragment that do not appear in a sample's matrix contribute 0.

The values are raw sums. For plots and comparisons between samples the notebook scaled them by
the largest inter term over all samples: terms / terms["inter"].max(); that is a choice of how
to view the data, so it is left to the user (docs/examplesrun.md, post-analysis).
"""

from __future__ import annotations

from collections.abc import Container, Mapping

import pandas as pd

from .config import AtomConfig


def fragment_sum(matrix: pd.DataFrame, core_atoms: Container[int], virtual_atoms: Container[int]) -> float:
    """Sum of the elements whose core atom (row) is in core_atoms and virtual atom (column) in virtual_atoms."""
    rows = [atom for atom in matrix.index if atom in core_atoms]
    columns = [atom for atom in matrix.columns if atom in virtual_atoms]
    return float(matrix.loc[rows, columns].sum().sum())


def etdac_terms(etdac: Mapping[str, pd.DataFrame], atom_config: AtomConfig) -> pd.DataFrame:
    """
    Transition-intensity terms of every sample.

    Args:
        etdac: {hash: ETDAC matrix}, e.g. from Scheme.run.
        atom_config: the fragments, groups and pairs (config.read_atom_config).
    Returns:
        One row per sample (index "hash", in the order of `etdac`); columns A->B, B->A, A->A,
        B->B, inter, intra, total, then for each pair G1->G2, G2->G1, G1<->G2.
    """
    a, b = atom_config.fragments
    atoms = {a.name: range(a.first, a.last + 1), b.name: range(b.first, b.last + 1)}  # inclusive ranges
    rows = {}
    for key, matrix in etdac.items():
        row = {
            f"{a.name}->{b.name}": fragment_sum(matrix, atoms[a.name], atoms[b.name]),
            f"{b.name}->{a.name}": fragment_sum(matrix, atoms[b.name], atoms[a.name]),
            f"{a.name}->{a.name}": fragment_sum(matrix, atoms[a.name], atoms[a.name]),
            f"{b.name}->{b.name}": fragment_sum(matrix, atoms[b.name], atoms[b.name]),
        }
        row["inter"] = row[f"{a.name}->{b.name}"] + row[f"{b.name}->{a.name}"]
        row["intra"] = row[f"{a.name}->{a.name}"] + row[f"{b.name}->{b.name}"]
        row["total"] = float(matrix.sum().sum())
        for first, second in atom_config.pairs:
            forward = fragment_sum(matrix, atom_config.groups[first], atom_config.groups[second])
            backward = fragment_sum(matrix, atom_config.groups[second], atom_config.groups[first])
            row[f"{first}->{second}"] = forward
            row[f"{second}->{first}"] = backward
            row[f"{first}<->{second}"] = forward + backward
        rows[key] = row
    terms = pd.DataFrame.from_dict(rows, orient="index")
    terms.index.name = "hash"
    return terms
