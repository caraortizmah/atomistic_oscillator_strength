# ADR 0002: The notebook is the numerical source of truth

- Status: accepted; revised 2026-11-28 (step 7): the package reproduces the notebook to a relative 1e-12, no longer bit for bit (see the last consequence)
- Date: 2026-11-26

## Context

The package was split out of `popmatrices/Bigscale/ETDAC_matrix_calculator.ipynb`.
That notebook reproduces `popmatrices/Bigscale/data_etdac_matrix.h5` exactly. The
package version had drifted: for example, it trimmed the virtual-population matrix,
which the notebook does not.

## Decision

The package must give the same numbers as the notebook.

1. The core-population matrix **is** trimmed with `remove_noncontrb` (all-zero MO
   columns removed), as the notebook does before `heatmap_ETDAC`. This is a technical
   safeguard, not a scientific step: it does not change the ETDAC result (a zero column
   adds zero to both products), but it prevents 0/0 = NaN in any later operation that
   normalises by column sums. It does **not** remove NaN values (`NaN != 0` is true), so
   it is not a guard against NaN already present in the inputs.
   The virtual-population matrix is **not** trimmed: zero columns carry no weight, but
   their existence is information.
2. The first product (core populations × oscillator strengths) is divided by 100 (percent scale). The second product (× virtual populations) is not. This is an intentional scale choice; the analysis uses the global pattern.
3. Products run over the MO labels the two matrices share.

## Alternatives considered

- Final result is normalized when is presented as heatmaps.

## Consequences

- The tests keep a frozen copy of the notebook's loop functions and assert equality
  (about 1e-12) against the package on random inputs.
- A golden test compares against `data_etdac_matrix.h5` when the data is present.
- Revision 2026-11-28 (step 7, vectorised `etdac_matrix`): the calculation uses matrix products instead of a loop over MOs. A matrix product adds the same terms in another order, and floating-point addition is not associative, so values may differ from the notebook in the last bits of a double. Measured on the 52 Phe-Tyr samples: 79 % of the values are bit-identical, the rest differ by at most 4.9e-16 relative (4 units in the last place), while the inputs carry about one decimal. Bit identity is therefore given up for speed (11x for one Phe-Tyr sample, about 100x for systems of 1000 atoms); all golden tests compare with a relative tolerance of 1e-12. The loop version is kept as a frozen reference (`tests/loop_reference.py`), and `tests/test_vectorised.py` compares both with a tolerance of 1e-14.
