# Installation guide for qm_etdac_calculator

## Requirements

- **OS**: Linux (primary support).
- **Python**: 3.11 or later.
- **Inputs**: matrices produced by [xas-qmol-parser](https://github.com/caraortizmah/x-ray_scripting_out) from ORCA XAS calculations (see [input-format.md](input-format.md)).

The Python dependencies (numpy, pandas, h5py) are installed automatically.

## Install

### From PyPI

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install qm-etdac-calculator
```

### From the repository

```bash
git clone https://github.com/caraortizmah/atomistic_oscillator_strength.git
cd atomistic_oscillator_strength
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

A virtual environment (`.venv`) keeps the program and its dependencies separate from the rest of your system. Activate it with `source .venv/bin/activate` whenever you want to use the program.

To set up a development environment (locked dependencies, tests), see [development.md](development.md).

## Verify the installation

```bash
python3 -c "from importlib.metadata import version; print(version('qm_etdac_calculator'))"
```

Expected output: the installed version, e.g. `1.2.1`.

Then check that the installation calculates correctly:

```bash
qm-etdac-test
```

Expected output: `self-check passed`. It calculates one small hand-computed sample and needs no input files ([examplesrun.md](examplesrun.md#self-check)).

## Run

Go to your project folder (the folder with your three list files) and run the calculation:

```bash
qm-etdac noauto --list-input F1 F2 F3
```

`F1`, `F2` and `F3` are the names of your three list files, in this order: core-MO populations, virtual-MO populations, core-electron transition intensities. For example, with the Phe–Tyr data shipped in the repository (in `tests/data/phe_tyr`): `qm-etdac noauto --list-input resA_MOcore_list.log resB_MOvirt_list.log corevirt_fosce_AB_list.log`. All modes, options and a full example: [examplesrun.md](examplesrun.md).

## Troubleshooting

### Command not found

If `qm-etdac` is not found after installation, check that the virtual environment is active and the package is installed:

```bash
source .venv/bin/activate
pip show qm_etdac_calculator
```

## Uninstall

```bash
pip uninstall qm_etdac_calculator
```

This removes only the program. Your results in `etdac_outputs/` are your data and are never touched.

Enjoy! :)
