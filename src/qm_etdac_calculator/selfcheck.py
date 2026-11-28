"""
Built-in self-check of the ETDAC calculation (`qm-etdac-test`).

One hand-computed sample runs through the real calculation (Operations.etdac_batch) and is
compared with its known answer. Nothing is read from or written to disk, so the check works
right after installation; it detects an installation that calculates wrongly, for example
numpy or pandas versions that change the results. Reading and validating input files is not
covered: `qm-etdac check` does that on your own data.

The sample is Case B of tests/test_handcomputed.py (the tests keep both copies equal):
2 core atoms (1, 2) x 2 virtual atoms (0, 1), with the quirks of real data.

    core MO 8 is all zero          -> removed by the core trimming (no numeric effect)
    core MO 9 has no transitions   -> not in the transition file, contributes nothing
    virtual MO 95 is all zero      -> kept (the virtual matrix is never trimmed), contributes 0
    T(atom 1) = [60*0.5, 60*0.2, 60*0.4]/100 = [0.30, 0.12, 0.24]   for virtual MOs 92, 93, 95
    T(atom 2) = [40*0.5, 40*0.2, 40*0.4]/100 = [0.20, 0.08, 0.16]
    E[1,0] = 0.30*0.3 + 0.12*1.0 = 0.21     E[1,1] = 0.30*0.7 = 0.21
    E[2,0] = 0.20*0.3 + 0.08*1.0 = 0.14     E[2,1] = 0.20*0.7 = 0.14
"""

from __future__ import annotations

import io
import math

import pandas as pd

from .etdac_calculator import OSC_INDEX, POP_INDEX
from .etdac_operations import Operations

CORE_CSV = """
num-1,sym,lvl,7,8,9
1,C,s,60.0,0.0,20.0
2,C,s,40.0,0.0,80.0
"""

OSC_CSV = """
virt\\core,7,8
92,0.5,0.9
93,0.2,0.0
95,0.4,0.0
"""

VIRT_CSV = """
num-1,sym,lvl,92,93,95
0,atom,lvlMO,0.3,1.0,0.0
1,atom,lvlMO,0.7,0.0,0.0
"""

EXPECTED = {(1, 0): 0.21, (1, 1): 0.21, (2, 0): 0.14, (2, 1): 0.14}  # (core atom, virtual atom): ETDAC
RELATIVE_TOLERANCE = 1e-12  # as the golden tests


def _frame(text: str, index_col: str) -> pd.DataFrame:
    """Parse the CSV text as the reader's last stage does (gate_controler, stage 3)."""
    return pd.read_csv(io.StringIO(text.strip() + "\n"), delimiter=",", index_col=index_col)


def run_selfcheck() -> list[str]:
    """
    Calculate the built-in sample and compare it with the hand-computed answer.

    Returns:
        The differences found, one line each; an empty list means the check passed.
    """
    key = "selfcheck"
    result = Operations().etdac_batch(
        {key: _frame(CORE_CSV, POP_INDEX)},
        {key: _frame(VIRT_CSV, POP_INDEX)},
        {key: _frame(OSC_CSV, OSC_INDEX)},
    )[key]
    rows, columns = list(result.index), list(result.columns)
    if rows != [1, 2] or columns != [0, 1]:
        return [f"atom labels differ: rows {rows}, columns {columns}; expected rows [1, 2], columns [0, 1]"]
    problems = []
    for (core_atom, virtual_atom), expected in EXPECTED.items():
        value = float(result.loc[core_atom, virtual_atom])
        if not math.isclose(value, expected, rel_tol=RELATIVE_TOLERANCE):
            problems.append(f"E[{core_atom},{virtual_atom}] = {value!r}, expected {expected!r}")
    return problems
