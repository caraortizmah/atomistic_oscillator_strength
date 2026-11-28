# Guide to run qm-etdac-calculator

## Available commands

The installed program provides two commands: `qm-etdac` runs the calculation, `qm-etdac-test` is a built-in self-check (see the end of this page). Without the installed console scripts, for example while developing, the same command runs as a Python module:

```bash
python -m qm_etdac_calculator.cli noauto --list-input F1 F2 F3
```

There are two ways to run the calculation: with the settings on the command line (`noauto`) or in a JSON file (`auto`). A third mode, `check`, validates the inputs of a JSON file without calculating.

### 1. noauto mode

```bash
qm-etdac noauto --list-input F1 F2 F3 [--paths-inout LOGS] [--verbose | --debug]
```

- `F1`, `F2`, `F3`: the three list files, in this order: core-MO populations, virtual-MO populations, core-electron transition intensities. Their format is described in [input-format.md](input-format.md); the theory is in equations 4 and 5 of the [publication](https://pubs.rsc.org/en/content/articlelanding/2025/cp/d4cp04615c).
- `LOGS`: the project folder that contains the three list files (see [Project folder](input-format.md#project-folder)). Without `--paths-inout`, the folder where you run the command.
- The results go to `LOGS/etdac_outputs/`: `data_etdac_matrix.h5` and the run log `data_etdac_matrix.log`. An earlier result there is kept as `data_etdac_matrix_oldversionN`, never overwritten.
- `--verbose` shows more detail on the screen; `--debug` also shows the full error trace, useful when reporting a problem.
- The older form `--paths-inout LOGS OUTPUT` is rejected: the output folder is no longer chosen, it is always `LOGS/etdac_outputs/`.

Example with the Phe-Tyr data shipped in the repository:

```bash
cd tests/data/phe_tyr
qm-etdac noauto --list-input resA_MOcore_list.log resB_MOvirt_list.log corevirt_fosce_AB_list.log
```

If an input is wrong, the program prints one line starting with `ERROR:`, writes no new result and stops with exit code 1. The run log in `etdac_outputs/` records the same message.

### 2. auto mode

```bash
qm-etdac auto CONFIG.json [--verbose | --debug]
```

The JSON file holds the same settings as the `noauto` command, under four keys, all required:

```json
{
  "corepop": "resA_MOcore_list.log",
  "virtpop": "resB_MOvirt_list.log",
  "etranscv": "corevirt_fosce_AB_list.log",
  "logspath": "tests/data/phe_tyr"
}
```

- `corepop`, `virtpop`, `etranscv`: the three list files, in the same order as `F1 F2 F3` of `noauto`, inside `logspath`.
- `logspath`: the project folder (see [Project folder](input-format.md#project-folder)), relative to the folder where you run the command, or absolute.
- The results go to `<logspath>/etdac_outputs/`, exactly as with `noauto`.
- The file is checked strictly: exactly these four keys, each value a non-empty text, no key twice. Files from older versions with an `outputpath` key are rejected: the output folder is no longer chosen.
- Every mistake in the file gives one line starting with `ERROR:` that names the file (for invalid JSON also the line and column), and the program stops with exit code 1.

Example: save the JSON above as `run.json` in the repository folder and run:

```bash
qm-etdac auto run.json
```

### 3. check mode

```bash
qm-etdac check CONFIG.json [--verbose | --debug]
```

`check` reads the same JSON file as `auto` and checks the inputs exactly as a run would: the list files, every CSV file they name, and that the three inputs contain the same samples. It calculates nothing and writes nothing: no `etdac_outputs/` folder, no run log. Use it before a long run, or after editing list files.

```bash
qm-etdac check run.json
# INFO: check passed: 52 samples, inputs valid; nothing calculated or written
```

A mistake in the inputs gives the same one line starting with `ERROR:` as a run, and exit code 1. `check` does not look at the output folder; problems there (for example `etdac_outputs` being a link) only appear when you run.

## Post-analysis: terms between fragments and atom groups

The ETDAC calculation covers the whole system. The post-analysis then splits the matrix of every sample into terms between two molecular fragments, A and B, and between groups of atoms such as aromatic rings. `X->Y` is the sum of the ETDAC elements whose core atom (where the core electron leaves) is in X and whose virtual atom (where it arrives) is in Y:

| Term | Meaning |
|------|---------|
| `A->B`, `B->A` | between the two fragments, in each direction |
| `A->A`, `B->B` | within each fragment |
| `inter` | `A->B + B->A`: transitions from one fragment to the other |
| `intra` | `A->A + B->B`: transitions within a fragment |
| `total` | the whole matrix; `inter + intra = total` when the two fragments include every atom |
| `G1->G2`, `G2->G1`, `G1<->G2` | for a pair of atom groups: both directions and their sum. Groups are subsets, so their terms are parts of the fragment terms (ring to ring between Phe and Tyr is part of `inter`) |

How these terms reveal charge transfer between pi-stacked aromatic amino acids is explained in the [publication](https://doi.org/10.1039/D4CP04615C).

The fragments and groups are given in a JSON file. The example for the Phe-Tyr data is `tests/data/phe_tyr/atom_groups.json`:

```json
{
  "fragments": {"PHE": [0, 22], "TYR": [23, 46]},
  "groups": {"PHE_ring": [6, 7, 8, 9, 10, 11], "TYR_ring": [29, 30, 31, 32, 33, 35]},
  "pairs": [["PHE_ring", "TYR_ring"]]
}
```

- Atoms are counted from 0, as in the input CSV files: the human atom number minus 1.
- `fragments`: exactly two, each `[first, last]` with both ends included; they must not overlap. They describe the core atoms: the core atoms in the core-MO population files (`resA_MOcore...csv`) should lie inside these ranges. This is not checked yet.
- `groups`: lists of atoms; a group may skip atoms (e.g. a ring). `pairs`: two different groups each.
- Names: letters, digits and `_`, starting with a letter; they become the column names of the results (e.g. `PHE->TYR`).
- Recommended residues: the post-analysis is meant for PHE, TYR, TRP and MET, the aromatic and sp2 residues that can take part in pi-mediated interactions. Other residues work technically, but they are not the scientific purpose of this method.

From Python, after a run:

```python
from qm_etdac_calculator import ConfigMan, Scheme
from qm_etdac_calculator.config import read_atom_config
from qm_etdac_calculator.etdac_editprinter import etdac_terms

config = ConfigMan(
    corepop="resA_MOcore_list.log",
    virtpop="resB_MOvirt_list.log",
    etranscv="corevirt_fosce_AB_list.log",
    logspath="tests/data/phe_tyr",
)
scheme = Scheme(config)
etdac = scheme.run(scheme.prepare_outputs())  # {sample hash: ETDAC matrix}
terms = etdac_terms(etdac, read_atom_config("tests/data/phe_tyr/atom_groups.json"))
print(terms[["inter", "intra", "total", "PHE_ring<->TYR_ring"]].head())
```

- The program is made for sets of samples (many geometries of one system). Even for a single geometry, give the three list files (F1, F2, F3) with one entry each. Single-sample examples, such as the plot below, are demonstrations.
- The terms are raw sums, one row per sample. For plots and comparisons between samples, the notebooks scaled them by the largest `inter` of all samples: `terms / terms["inter"].max()`. That is a choice of how to view the data, so it is left to you.

## Plotting

The program does not draw plots: every analysis needs its own figures. This script is a starting point to copy and adapt; it draws the ETDAC matrix of one sample as a heatmap, scaled to 0-1 as in the notebooks. As above, one sample is a demonstration; the results file holds every sample of the set.

```python
# Heatmap of the ETDAC matrix of one sample: a starting point to copy and adapt.
# Needs matplotlib (pip install matplotlib); h5py and numpy come with qm_etdac_calculator.
import h5py
import matplotlib.pyplot as plt
import numpy as np

RESULTS = "etdac_outputs/data_etdac_matrix.h5"  # the file written by qm-etdac
SAMPLE = "f13"  # the hash of the sample, as in the list files
DESCRIPTION = r"Phe-Tyr $\pi$-stacked at 3.8 $\AA$, see doi:10.1039/D4CP04615C"  # what the sample is

with h5py.File(RESULTS, "r") as f:
    records = f[f"sample_{SAMPLE}"]["ETDAC_matrix"][()]
core_field, *virtual_fields = records.dtype.names
core_atoms = records[core_field]  # rows: core atoms
virtual_atoms = [int(name) for name in virtual_fields]  # columns: virtual atoms
matrix = np.column_stack([records[name] for name in virtual_fields])

# Scale this sample to 0-1, as the notebooks did for heatmaps (a choice of how to view the data).
scaled = (matrix - matrix.min()) / (matrix.max() - matrix.min())

fig, ax = plt.subplots(figsize=(12, 5))
image = ax.imshow(scaled, cmap="Oranges", vmin=0, vmax=1, aspect="auto")
# Atoms are counted from 0 in the files (the human atom number minus 1): add 1 for the labels.
ax.set_xticks(range(len(virtual_atoms)), [atom + 1 for atom in virtual_atoms], fontsize=7)
ax.set_yticks(range(len(core_atoms)), [atom + 1 for atom in core_atoms], fontsize=7)
ax.set_xlabel("virtual atom (counted from 1)")
ax.set_ylabel("core atom (counted from 1)")
ax.set_title(f"Sample {SAMPLE}: {DESCRIPTION}\nETDAC matrix, scaled to 0-1")
fig.colorbar(image, ax=ax, label="ETDAC (scaled)")
fig.tight_layout()
fig.savefig(f"etdac_heatmap_{SAMPLE}.png", dpi=110)
```

For sample `f13` of the Phe-Tyr data, the pi-stacked pair at a separation of 3.8 A, it draws (change `SAMPLE` and `DESCRIPTION` for your own sample):

![ETDAC matrix of the Phe-Tyr sample f13](images/etdac_heatmap_f13.png)

The strongest contributions lie on the aromatic rings (core atoms 7-12 of Phe and 30-34, 36 of Tyr, counted from 1), including transitions from one ring to the other. The [published work](https://doi.org/10.1039/D4CP04615C) shows some of these heatmaps for interesting range of separations.

## Self-check

```bash
qm-etdac-test
# qm_etdac_calculator 1.2.0.dev0: self-check passed (a hand-computed sample, 2 core atoms x 2 virtual atoms, reproduced)
```

`qm-etdac-test` calculates one small sample whose ETDAC matrix was worked out with pencil and paper, and compares the result with that answer. It reads and writes no files, so you can run it right after installing, for example after an update of numpy or pandas. If the result differs, it prints `self-check FAILED` with the differing values and stops with exit code 1: the installation does not calculate correctly, and the program should not be used until this is solved. Your own input files are checked with `qm-etdac check` (see above).
