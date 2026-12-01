# Developer guide for qm_etdac_calculator

The program calculates the ETDAC matrix described in the [README](../README.md); that calculation is its purpose. This guide is for developers: how the program is built around the calculation, how it is tested, logged and debugged, how it is hardened, and where it is meant to grow. Read it in order: the science core first, then the machinery that serves it.

## 1. Architecture

### Module map (reading order)

| Module | Role | Receives | Gives back |
|--------|------|----------|------------|
| `etdac_operations.py` | **science core**: the ETDAC calculation. `etdac_matrix` (one sample), `Operations.etdac_batch` (all samples) | three `{hash: DataFrame}` dicts: core-MO populations, virtual-MO populations, core-electron transition intensities | `{hash: ETDAC matrix}` (core atom × virtual atom) |
| `etdac_calculator.py` | one run from start to end: `Scheme(config).prepare_outputs()`, then `run(paths)`; `check()` reads and validates the inputs the same way, without calculating or writing | `ConfigMan` (and optionally `Operations`) | the results, written to `paths.h5` with provenance; also returned as `{hash: ETDAC matrix}` |
| `etdac_editprinter.py` | post-analysis: `etdac_terms(etdac, atom_config)` splits each ETDAC matrix into the terms between two fragments (A->B, B->A, A->A, B->B, inter, intra, total) and between pairs of atom groups | `{hash: ETDAC matrix}` and the atom configuration (`config.read_atom_config`) | one row of raw sums per sample |
| `gate_controler.py` | reading the inputs: `Controler(data_root).load_dict_data(list_file, index_col)` | a list file and the CSV files it names | `{hash: DataFrame}`; `Controler.inputs_read` (path and SHA-256 of every file used) |
| `validation.py` | the input rules: used while reading (hashes, CSV structure and values, population sums) and by `etdac_batch` (the same samples in all three inputs) | raw lines and cells; the three sets of hashes | nothing, or an `InputError` / a warning |
| `outputs.py` | writing the results: `prepare_outputs`, `write_etdac_h5` | the results and `inputs_read` | `etdac_outputs/data_etdac_matrix.h5` |
| `config.py` | the run settings: `ConfigMan` (the three list files and the logs folder, i.e. the project folder); checks nothing itself | the documented keys (`corepop`, `virtpop`, `etranscv`, `logspath`) | `list_files()`: the paths of the three list files; `output_dir()`: `etdac_outputs/` inside the logs folder, the only place a run writes (ADR 0007); `read_config(path)`: the settings from the JSON file of `qm-etdac auto` (strict schema, `InputError` for every mistake); `read_atom_config(path)`: fragments, atom groups and pairs for the post-analysis (same JSON rules) |
| `cli.py` | the `qm-etdac` command (`noauto`, `auto`, `check`) and `qm-etdac-test` (runs `selfcheck`): `main(argv)` parses the arguments or reads the JSON file, configures logging (console, then the run log next to the results) and runs `Scheme`; `InputError`/`OutputError` become one `ERROR:` line and exit code 1 | the command line | exit code; results and run log in `LOGS/etdac_outputs/` |
| `selfcheck.py` | the built-in self-check (`qm-etdac-test`): one hand-computed sample (Case B of `tests/test_handcomputed.py`) through `Operations.etdac_batch`, in memory | nothing | the differences from the known answer (empty when it passes) |
| `logging_setup.py` | log configuration for the program entry point; `untrusted()` for values from input files, `untrusted_path()` for paths in messages | verbosity, log file path | configured loggers |
| `errors.py` | `InputError` (bad input files), `OutputError` (unusable output location) | | |

Terms: the third input is called **oscillator strengths** in the code, in the CSV files (`corevirt_fosce`, f = oscillator strength) and in ORCA. The user documentation and the program's messages to users call it **core-electron transition intensities**.

### What each part receives and gives back

```mermaid
flowchart TD
    LF["3 list files<br/>+ CSV matrices"] --> C["gate_controler.Controler<br/>load_dict_data()"]
    V["validation.py<br/>rules"] -. used by .-> C
    V -. same samples .-> OP
    C -->|"3 x {hash: DataFrame}"| OP["etdac_operations<br/>Operations.etdac_batch()<br/>calls etdac_matrix() per sample"]
    OP -->|"{hash: ETDAC matrix}"| W["outputs.write_etdac_h5()"]
    C -->|"inputs_read:<br/>(path, sha256)"| W
    P["outputs.prepare_outputs()"] -->|"paths of .h5 and .log"| W
    W --> H["data_etdac_matrix.h5<br/>sample_hash groups<br/>+ provenance"]
    S["etdac_calculator.Scheme:<br/>orchestration;<br/>CLI: configure_logging()"] -. calls .-> C
    S -. calls .-> OP
    S -. calls .-> P
    S -. calls .-> W
```

Errors travel up as `InputError` or `OutputError` and are printed by the CLI as one line; anything else is a program bug and keeps its traceback.

### Design rules

- Classes where there is state to protect (`Controler`: the data root and the files read; `Operations`: calculation options), functions where there is none.
- Libraries emit, applications configure: modules only log; only the entry point configures logging.
- The calculation never reads or writes files, and the reading and writing never calculate. A new input format or output format changes one module, not the science core.

## 2. Development setup

```bash
git clone https://github.com/caraortizmah/atomistic_oscillator_strength.git
cd atomistic_oscillator_strength
scripts/dev-setup.sh          # creates .venv and installs the locked dependencies + the package (editable)
source .venv/bin/activate
pytest                        # all tests green
pre-commit install            # runs ruff and mypy before each commit
```

What `scripts/dev-setup.sh` does, step by step:

```bash
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
python3 -m pip install --require-hashes -r requirements-dev.txt
python3 -m pip install --no-deps -e .
```

- All build configuration and dependencies are declared in `pyproject.toml` (PEP 621). There is no `setup.py` or `requirements.txt`. Any folder name matching `venv*/` or `.venv*/` is ignored by git.
- `requirements-dev.txt` is a hashed lock file generated from `pyproject.toml` with pip-tools (ADR 0001). It installs exactly the recorded versions, and pip refuses any download whose hash does not match. It contains numpy, pandas, h5py (runtime), pytest and pytest-cov (testing), ruff and mypy (checks before each commit and in CI), pre-commit (runs them), build and twine (build the package and check it before a release) and pip-tools (to regenerate the lock file).
- `--no-deps -e .` installs the package in editable mode without dependencies, because they already came from the lock file.

### Checks before each commit (pre-commit)

`pre-commit install` (once per clone) makes git run two checks before every commit: ruff (`ruff check`: errors, import order, line length and the `S` security rules) and mypy (types in `src`). If one fails, the commit stops; fix the reported lines and commit again. Run both by hand with `pre-commit run --all-files`, or directly with `ruff check .` and `mypy`. Their settings are in `pyproject.toml` (`[tool.ruff]`, `[tool.mypy]`).

The hooks in `.pre-commit-config.yaml` are local (`language: system`): they run the ruff and mypy installed in `.venv` from the hashed lock, instead of letting pre-commit download its own copies. This keeps one source of versions: the commit check, CI and your terminal run the same tools, and nothing is installed without a hash check (pre-commit's own downloads are not hash-checked, and their pinned versions would drift from the lock). It also needs no network at commit time.

What this affects: the hooks need the project's `.venv` active (or `ruff` and `mypy` on the `PATH`) when you commit. If a commit fails with "Executable `ruff` not found" (or `mypy`), activate the environment (`source .venv/bin/activate`) or rebuild it with `scripts/dev-setup.sh`. Commits from a graphical git client may not see the environment; commit from a terminal with `.venv` active. After changing ruff or mypy versions, recompile the lock (below); the hooks follow automatically.

The same checks run in CI (`.github/workflows/ci.yml`) on every push and pull request, on Python 3.11 and 3.14: the locked install, ruff, mypy and pytest (including the golden tests); on 3.11 also the lock check (below) and the package build with `twine check`. The workflow token can only read the repository, and the actions are pinned to commit SHAs.

`git commit --no-verify` skips the checks. Use it only when the checks cannot run or fail for a reason unrelated to your change, for example: `.venv` is broken and you need to save your work before rebuilding it; a new ruff or mypy version reports errors in code you did not touch; or you want to save unfinished work on a personal branch before stopping for the day. It is not for getting past a real problem the checks found in your own change: fix those lines instead. Skipping is local only: CI runs the same checks on every push and pull request, so a skipped check is still caught there.

### Updating the lock file

After changing dependencies in `pyproject.toml`, compile the lock with Python 3.11 and sync your `.venv`. `.venv` is for development; a separate conda environment (here `etdac-lock`) only provides Python 3.11 for compiling the lock. Keep one environment active at a time, or the shell may run the tool of the other one (the lock header then says the wrong Python version).

```bash
deactivate                                          # leave .venv, if it is active
conda create -n etdac-lock python=3.11              # once
conda activate etdac-lock
python -m pip install pip-tools==7.7.0              # once; the version the lock pins
python --version                                    # must say 3.11.x
python -m piptools compile --extra dev --generate-hashes --allow-unsafe --strip-extras \
    -o requirements-dev.txt pyproject.toml
head -3 requirements-dev.txt                        # line 2: "with Python 3.11"
conda deactivate
source .venv/bin/activate
pip-sync requirements-dev.txt && python3 -m pip install --no-deps -e .
```

To upgrade all pinned versions, add `--upgrade` to `pip-compile`. The lock is compiled on Python 3.11, the oldest supported version, and installs on 3.11 to 3.14 (Linux). Compiled on a newer Python, it can pin versions that do not install on 3.11 (numpy 2.5 needs Python 3.12). CI recompiles it on 3.11 and fails if the result differs from the committed file.

### Cleaning generated files

```bash
deactivate                     # if .venv is active
scripts/clean.sh --dry-run     # list what would be removed
scripts/clean.sh               # remove caches, build output, egg-info, __pycache__
scripts/clean.sh --all         # also remove .venv (rebuild with scripts/dev-setup.sh)
```

It never touches source code, data, outputs, `.notes/` or `.git/`.

### Releasing a version

1. Set the version in `src/qm_etdac_calculator/__init__.py` (`__version__`, the single source) and wherever the docs show it: `grep -rn "<old version>" docs README.md`.
2. In `CHANGELOG.md`, rename `## [Unreleased]` to `## [x.y.z] - YYYY-MM-DD` and add a new, empty `## [Unreleased]` above it.
3. Reinstall (`python3 -m pip install --no-deps -e .`), then `pytest`, `pre-commit run --all-files` and `qm-etdac-test`; commit and push. Before the tag, check the committed state from scratch: `git clone <this repository> /tmp/check`, then `scripts/dev-setup.sh`, the same three checks, and one run of `qm-etdac noauto` on `tests/data/phe_tyr`; and read the user docs for stale sentences and links. Compare results value by value within a tolerance, never byte by byte: each `.h5` carries its own provenance (time, version, input paths).
4. When both CI jobs are green on that commit: `git tag -a vx.y.z -m "qm_etdac_calculator x.y.z"` and `git push origin vx.y.z`, so the tag points at code that passed.
5. The tag starts `.github/workflows/release.yml`: it stops unless the tagged commit is on `main` and the tag equals `v` + `__version__`; then it runs the tests, builds the package, checks it with `twine check` and uploads it to TestPyPI.
6. Check TestPyPI: the project page (https://test.pypi.org/project/qm-etdac-calculator/) and an install in a fresh environment: `pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ qm-etdac-calculator==x.y.z`, then `qm-etdac-test`.
7. Approve the waiting `publish-pypi` job in the run on GitHub (Actions); it uploads the same files to PyPI. Check https://pypi.org/project/qm-etdac-calculator/ and `pip install qm-etdac-calculator`.
8. On GitHub, Releases, Draft a new release from the tag: title `x.y.z`, a short summary and the paper DOI, then the CHANGELOG section; set it as the latest release (not a pre-release).

A version uploaded to PyPI can never be replaced, not even after deleting it: TestPyPI comes first, and a mistake is fixed with the next patch version.

How the upload is protected (trusted publishing): PyPI and TestPyPI each trust only this repository, the workflow `release.yml` and one GitHub environment (`testpypi`, `pypi`); no password or token is stored anywhere. Only the two upload jobs may request the short-lived identity token (`id-token: write`). The `pypi` environment accepts only tags matching `v*`, needs the maintainer's approval, and has no administrator bypass.

The wheel contains only the package; the source archive adds README, LICENSE and `pyproject.toml` (`MANIFEST.in` prunes the tests). `plot/`, `popmatrices/`, `docs/` and the test data are in the repository only.

## 3. Tests

With the development environment active (`source .venv/bin/activate`):

```bash
pytest                      # all tests
pytest -m "not golden"      # skip the five golden tests on real data
pytest -m golden            # only the golden tests
pytest tests/test_handcomputed.py -k case_a   # one file, one test
```

### Which tests cover which module

```mermaid
flowchart LR
    subgraph core["Science core"]
        OPS["etdac_operations.py"]
        EDP["etdac_editprinter.py<br/>(post-analysis)"]
    end
    subgraph machinery["Machinery"]
        GC["gate_controler.py"]
        VAL["validation.py"]
        OUT["outputs.py"]
        LOG["logging_setup.py"]
        CFG["config.py"]
        SCH["etdac_calculator.py<br/>(Scheme)"]
        CLI["cli.py"]
        SELF["selfcheck.py"]
    end
    T1["test_handcomputed.py<br/>pencil-and-paper cases"] --> OPS
    T2["test_notebook_equivalence.py<br/>vs notebook_reference.py"] --> OPS
    T3["test_golden.py<br/>52 Phe-Tyr samples"] --> OPS
    T4["test_controler.py"] --> GC
    T5["test_validation.py"] --> VAL
    T6["test_outputs.py<br/>incl. end-to-end golden"] --> OUT
    T6 -. end to end .-> GC
    T6 -. end to end .-> OPS
    T7["test_logging.py"] --> LOG
    T8["test_config.py"] --> CFG
    T9["test_scheme.py<br/>incl. end-to-end golden"] --> SCH
    T10["test_cli.py<br/>incl. end-to-end golden"] --> CLI
    T11["test_selfcheck.py<br/>vs Case B and notebook_reference.py"] --> SELF
    T12["test_editprinter.py<br/>vs editprinter_reference.py"] --> EDP
```

The calculation is tested in three layers:

| File | Layer | What it proves |
|------|-------|----------------|
| `tests/test_handcomputed.py` | hand-computed | tiny cases you can check with pencil and paper (see the comments in the file) |
| `tests/test_notebook_equivalence.py` | notebook equivalence | the package computes exactly what the reference notebook computes, on random inputs shaped like real data |
| `tests/test_golden.py` | golden | the package reproduces the published Phe–Tyr results (52 geometries, 3.5–11.0 Å) |

The machinery has one test file per module (`test_controler.py`, `test_validation.py`, `test_outputs.py`, `test_logging.py`, `test_config.py`, `test_scheme.py`, `test_cli.py`, `test_selfcheck.py`). Four golden tests compare the Phe–Tyr data with the reference file, each through one more layer of the program: `test_golden.py` (the calculation only, inputs read by the notebook's loader), `test_outputs.py` (the package's loader, the calculation and the writer), `test_scheme.py` (the same through `Scheme`) and `test_cli.py` (the same through the `qm-etdac noauto` command). Run them alone with `pytest -m golden`.

`test_editprinter.py` checks the post-analysis terms on a hand-computed case and against the notebook's own loop (frozen in `tests/editprinter_reference.py`, not to be edited) on the 52 Phe–Tyr reference results, including the notebook's scaling for plots.

`test_selfcheck.py` keeps the built-in sample of `qm-etdac-test` equal to Case B of `test_handcomputed.py` and checks its answer against the notebook reference, because `tests/` is not installed and the self-check carries its own copy.

- The golden data set is the π-stacked phenylalanine–tyrosine pair of the paper cited in the README; its origin and format are described in `tests/data/phe_tyr/README.md`.
- `tests/notebook_reference.py` is a frozen, verbatim copy of the notebook's functions. It is the reference the package is compared against and must not be edited (ADR 0002).
- "Random" inputs use fixed seeds, so every run is identical. They test the arithmetic, not the chemistry; the chemistry is covered by the golden tests.
- Each rule is tested in pairs: an input that must be rejected and one just inside the limit that must pass.

### Why the tests compare against the notebook

The reference notebook (`popmatrices/Bigscale/ETDAC_matrix_calculator.ipynb`) produced the published results, so it is the only trusted definition of a correct ETDAC matrix. The package is a rewrite of it: new structure, new names, a vectorised kernel. Rewrites can change behaviour silently (a label mismatch handled differently, the ÷100 moved).

- **Test oracle.** `tests/notebook_reference.py` is a frozen copy of the notebook's functions: a trusted source of correct answers the package is checked against.
- **Differential testing.** The 52 real samples happen to have no all-zero columns and sorted atoms. With the notebook's code in the tests, both implementations can be given *any* input (random matrices, partial label overlaps, zero columns) and must agree. This explores cases the real data never contains.
- **Verbatim, never edited.** If the copy were "fixed", it would stop being a reference, and a test could pass while both versions are wrong in the same way. It keeps the notebook's style (including bare `except:`) because it is evidence, not code to maintain.
- **Characterization test** (M. Feathers): before refactoring legacy code, capture what it does as tests, then refactor under their protection. A failure points at the package, because the reference never changes.

### When to retire the notebook reference

The notebook reference is a transition tool, not a permanent part of the test suite. Retire it deliberately, with a new ADR superseding ADR 0002, when both are true:

1. A release of the package has been validated against the notebook (all three test layers green), so the package's own outputs can become the reference.
2. The method is intentionally changed or extended (a new weighting, a new normalisation), so "same numbers as the notebook" is no longer the goal and the equivalence test would block legitimate changes.

Then: delete `tests/notebook_reference.py` and `tests/test_notebook_equivalence.py`, keep the hand-computed and golden tests, and regenerate the golden reference with the released package (recording its version and provenance, ADR 0006). Until then, keep it.

## 4. Logging and debugging

### Logging

- Every module logs through its own logger: `logger = logging.getLogger(__name__)`. Modules never configure logging; only the program entry point calls `qm_etdac_calculator.logging_setup.configure_logging()`.
- Console (stderr): INFO and above by default; DEBUG with `--verbose` or `--debug`. `--debug` also shows full tracebacks (CLI).
- Log file: every run writes a DEBUG log next to its results (`data_etdac_matrix.log`), rotated together with the `.h5` file and never overwritten (ADR 0003); together with the provenance attributes (ADR 0006) it records how each result was produced.
- Known limit: the run log is opened after the output folder is prepared, because only then is its name free. The WARNING that an earlier result was kept as `_oldversionN` is therefore shown on the console but not written to the new run log.
- No `NullHandler` on purpose: when the package is used without configuration (e.g. from a notebook), Python still prints WARNING and above, so validation warnings are never lost.
- Values that come from input files go into messages through `untrusted()` (see section 5). Paths go through `untrusted_path()`: escaped the same way, but complete up to 4096 characters (the Linux path limit), so a message always shows which folder or file is meant.
- Write log calls as `logger.debug("%s: …", value)`, not with f-strings: the text is only built if the message is actually emitted.

In tests, the `caplog` fixture captures log records:

```python
def test_something(caplog):
    caplog.set_level(logging.DEBUG, logger="qm_etdac_calculator")
    ...  # run the code
    assert "expected text" in caplog.text
```

### When a test fails: the diagnosis path

```mermaid
flowchart LR
    A["find the test<br/>grep -n 'def test_...' tests/*.py"] --> B["run it alone<br/>pytest 'tests/file.py::test_name'"]
    B --> C["more detail<br/>pytest -vv"]
    C --> D["see the logs live<br/>pytest -o log_cli=true<br/>--log-cli-level=DEBUG"]
    D --> E["stop at the failure<br/>pytest -x --pdb"]
    E --> F["results look impossible?<br/>scripts/clean.sh<br/>(stale bytecode)"]
```

### Debugging

- `breakpoint()` anywhere in the code stops there and opens the Python debugger (pdb). Useful commands: `n` next line, `s` step into, `c` continue, `p expr` print, `l` list code, `q` quit. Remove it before committing.
- `pytest --pdb` opens the debugger at the point where a test fails; `pytest -x --pdb` stops at the first failure.
- `python -m pdb script.py` runs a script under the debugger from the first line.
- If results look stale after editing code, clear the bytecode cache: `scripts/clean.sh`.

VS Code: create `.vscode/launch.json` (ignored by git) with, for example:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "pytest: current file",
      "type": "debugpy",
      "request": "launch",
      "module": "pytest",
      "args": ["${file}", "-x", "-q"],
      "justMyCode": false
    }
  ]
}
```

Set breakpoints by clicking left of a line number, then run this configuration (F5).

## 5. Hardening: security and robustness

Hardening is a feature that serves the calculation: a wrong or hostile input must never produce a silent, plausible-looking result, and a result must never be lost or untraceable. The principle is an allowlist that fails closed: describe what valid data looks like, reject everything else with an error that names the sample and file. The reasons and the rejected alternatives are in the ADRs.

### Defences along the data path

```mermaid
flowchart LR
    F["input file"] --> R["read once, capped<br/>size limits"]
    R --> T["text checks<br/>UTF-8, line endings,<br/>invisible characters"]
    T --> S["structure and values<br/>explicit rules,<br/>before pandas"]
    S --> PD["pandas parses<br/>the checked text"]
    PD --> CALC["ETDAC calculation"]
    CALC --> WR["write: never overwrite<br/>rotation, temporary file,<br/>hard-link publish"]
    WR --> PR["provenance<br/>SHA-256 of the<br/>checked bytes"]
    S -. "InputError: stop" .-> X["one-line error<br/>naming sample and file"]
    WR -. "OutputError: stop" .-> X
```

| Measure | Against | Where | Record |
|---------|---------|-------|--------|
| path policy: relative paths only, resolved inside the data root, symlinks followed, `is_relative_to` (never string prefixes) | path traversal (CWE-22), symlink redirection (CWE-59) | `gate_controler.Controler` | ADR 0003, ADR 0004 |
| read the bytes once; check them; parse the same bytes | file swapped between check and use (TOCTOU, CWE-367) | `Controler._read_csv` | ADR 0005 |
| size limits, read with at most limit + 1 bytes | resource exhaustion (CWE-400) | `gate_controler.read_limited` | ADR 0005 |
| reject control, zero-width and bidirectional characters | "Trojan Source" (CVE-2021-42574), hidden content, terminal codes | `gate_controler.read_text_lines` | ADR 0005 |
| explicit number pattern before `float()`; no `nan`, `inf`, `=`, `+`, `@` at the start | NaN spreading silently; CSV/formula injection when values reach a spreadsheet | `validation.check_csv_values` | ADR 0005 |
| check the raw text before pandas parses it | parsers deciding silently (renamed duplicate labels, empty cells to NaN, quoting) | `validation.check_csv_structure` | ADR 0005 |
| `untrusted()` (repr, truncated), `untrusted_path()` (repr, complete paths) and `SafeFormatter` (escapes control characters) | log and terminal injection (CWE-117) | `logging_setup` | ADR 0005 |
| never overwrite: `_oldversionN` rotation with a warning, temporary file, publish with `os.link` | lost results; a second run replacing a result | `outputs` | ADR 0003 |
| provenance: program, version, UTC time, SHA-256 of every input file | untraceable results | `outputs.write_etdac_h5` | ADR 0006 |
| hashed lock file | tampered or substituted dependencies (supply chain) | `requirements-dev.txt` | ADR 0001 |

Output encoding is context-aware: validation on input is not enough, so every output encodes for its own context (JSON with `json.dumps`, log lines through `untrusted()`). See ADR 0005, "Security distinction 1" and "2".

## 6. Scaling and future adaptations

The program runs on a workstation or as a batch job on a cluster, e.g. submitted with SLURM: it is a Python package with no GUI and no interactive steps. The next adaptations are listed in [project-state.md](project-state.md) (Future), first of all:

How long runs take and how much memory and disk they need, measured and extrapolated from 100 to 1 000 000 samples, and where the time of a run goes: [performance-and-scale.md](performance-and-scale.md).

- **Authorized data roots on clusters** (priority 1 for the next release): data roots on shared project or scratch space are authorized explicitly by the user, never guessed; temporary working files stay inside the same authorized path; no lateral movement between folders. The same least-privilege rules that protect a workstation run then hold for every job on a shared cluster.
- Size limits configurable (fixed values become defaults).
- Many list files per system (e.g. 1 000 000 samples in 100 files), with hashes unique across all of them.
- Unique output names or IDs, and a real solution for results of other jobs or systems in the same output folder.

Extension points: a new input format changes `gate_controler.py` and `validation.py`; a new output format changes `outputs.py`; a new method or normalisation changes `etdac_operations.py` and needs a new ADR (it would supersede ADR 0002).
