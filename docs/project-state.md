# Project state: qm_etdac_calculator

_Last updated: 2026-12-01 - Release 1.2.1 published on PyPI; plans of 1.2.0 and 1.2.1 archived_

## How to resume

<!--
Paste the original working prompt plus this file into a new conversation.
 If you have it locally, also paste `.notes/restart.md` and `.notes/collaboration-playbook.md` (private, not in git).
-->
In case of assistance, this file serves as context for a prompt into a conversation. The archive (`docs/archive/`) holds finished plans; read it only when a question needs the history.

## Where we are

- Release 1.2.1 is published on PyPI (`pip install qm-etdac-calculator`) and on GitHub (tag `v1.2.1`, 2026-11-30); release 1.2.0 is GitHub-only (tag `v1.2.0`). `pytest` gives 394 passed, including five golden tests; CI is green on Python 3.11 and 3.14. The finished plans of 1.2.0 and 1.2.1 (steps 0 to 11), the 1.2.0 target and the decisions no longer in force are in [archive/project-state-1.2.md](archive/project-state-1.2.md). Next: the first task of the Future list (`CITATION.cff`).
- The calculation runs end to end from the command (`qm-etdac noauto`, `qm-etdac auto`) and from Python (`ConfigMan`, `Scheme`, shown in the README), and reproduces the published Phe–Tyr results to a relative 1e-12 (bit for bit before the vectorisation of step 7; ADR 0002). `qm-etdac check` validates inputs without calculating; `qm-etdac-test` is a built-in self-check. The post-analysis (`etdac_terms`, fragments and atom groups from a JSON file) reproduces the notebook's terms; plots stay outside the package (a copy-and-adapt script in `docs/examplesrun.md`). Still broken (notebook leftovers): `etdac_editprinter.py` (step 6b) and `bin/manager_etdac.py` (deleted at step 10a).
- The documentation is split for two audiences: users (README, `docs/input-format.md`, `docs/installation.md`) and developers (`docs/development.md`, the ADRs, this file).
- The notebook `popmatrices/Bigscale/ETDAC_matrix_calculator.ipynb` reproduces `popmatrices/Bigscale/data_etdac_matrix.h5` exactly (checked on samples f00 and f13). This is the golden reference.

## Decisions

Decisions keep their IDs; they are grouped by topic, the calculation first.

### Science and calculation

| ID  | Decision | Record |
|-----|----------|--------|
| D2  | The notebook is the numerical source of truth. Core matrix trimmed (technical safeguard against 0/0 = NaN, no effect on results); virtual matrix untrimmed; ÷100 on the first product only. Revised 2026-11-28 (step 7): reproduced to a relative 1e-12, not bit for bit, because the vectorised calculation adds in another order (measured at most 4.9e-16); the loop is kept as a frozen test reference. | ADR 0002 |
| D7  | Tests in three layers: hand-computed synthetic, notebook equivalence, golden (local only for now). `*.csv` stays ignored; synthetic data is generated at test time. | here |
| D9  | `etdac_editprinter` becomes tested functions in 1.2.0. Atom ranges come from a config file, not code. | here |
| D10 | I implement the vectorised `ts_psb_acore_bvirt`, keeping the loop version as an explanatory comment. | here |
| D16 | Golden data set: Phe–Tyr, 52 geometries 3.5–11.0 Å (`f10`–`f61`, the paper's range), committed in `tests/data/phe_tyr/` with its reference output (cut from the notebook's `.h5`). Hashes keep their original IDs; `f<number>` is only a convention. | here |
| D24 | Population warnings: one warning per CSV file combining values above 100 % and MO column sums above 100 % ("at the edge" up to 102.5 %, "beyond the rounding tolerance" above); sums with `math.fsum` plus a 1e-9 tolerance; sums below 100 % are normal and give no warning; oscillator strengths have no 100 limit. | ADR 0005 |
| D28 | Terms: the user documentation and the program's messages to users say "core-electron transition intensities" for what the code, the CSV files (`corevirt_fosce`) and ORCA call oscillator strengths. | here |

### Packaging and engineering

| ID  | Decision | Record |
|-----|----------|--------|
| D1  | Lock dependencies with pip-tools (hashed). Revisit uv for Docker/n8n. | ADR 0001 |
| D4  | CLI keeps the documented names: `qm-etdac noauto`, `qm-etdac auto`, `qm-etdac check`, `qm-etdac --help`, `qm-etdac-test` (built-in self-check). | here |
| D5  | Python >= 3.11. Next release 1.2.0. | here |
| D6  | `src/` layout. Nothing in `plot/` or `popmatrices/` is moved, renamed or deleted. | here |
| D8  | Logging with stdlib `logging`; `--verbose` and `--debug` flags. Debugging guide in `docs/development.md`. | here |
| D11 | Private notes live in `.notes/`, excluded via `.git/info/exclude`. Public notes: this file and `docs/adr/`. | here |
| D12 | License: GPL v3 or any later version (SPDX `GPL-3.0-or-later`), stated in `pyproject.toml` and `README.md`. | here |
| D13 | Single-source version: `__version__` in `__init__.py`, read statically by setuptools. | here |
| D14 | Developer setup via `scripts/dev-setup.sh` (create `.venv`, install from the lock file - requirements-dev.txt). The lock file is regenerated only on purpose, when dependencies change. `scripts/clean.sh` removes generated artefacts (`--all` also `.venv`). | here |
| D15 | Classes where there is state to protect, functions where there is none: `Operations` (calculation options, e.g. `trim_core=True`), `Controler` (data root, output folder), `Scheme` (orchestration), `ConfigMan` (run settings). Single-sample kernel `etdac_matrix` (was `ts_psb_acore_bvirt`); all samples `Operations.etdac_batch` (was `heatmap_ETDAC` + formatting), returning a dict `{hash: matrix}`. | here |
| D18 | Output `.h5` files carry provenance: program, version, UTC time, SHA-256 of every input. | ADR 0006 |
| D19 | Logging: console INFO by default, DEBUG with `--verbose`/`--debug`; a DEBUG log file next to every run's results (never overwritten); no `NullHandler`, so warnings stay visible when the package is used without configuration; `SafeFormatter` + `untrusted()` against log injection. | here |
| D26 | Scope rule (80:20): the non-critical remainder of a change goes to the Future list instead of being built now, unless it is urgent or critical for security or code structure. | here |
| D27 | Documentation for two audiences: users first (README with a process flowchart, `docs/input-format.md`, `docs/installation.md`: the science, how to install and run, the input format), developers second (`docs/development.md`: architecture, setup, tests, logging and debugging, hardening, scaling; four flowcharts). Hardening is a feature that serves the calculation and is documented for developers. | here |
| D30 | Provenance (implements D18): `Controler.inputs_read` records every file whose content passed the checks, with its path relative to the data root and the SHA-256 of the checked bytes (never a second read); `input_files` is written with `json.dumps`. Added hardening (not essential): ASCII-only JSON, only checked files recorded with de-duplication, inputs required by the writer. | ADR 0006 |
| D31 | Purpose audit before the release (step 10a): the software reads as an ETDAC calculator first (README and `etdac_operations.py`), everything else as machinery; user docs never need developer docs; developer docs cover security, modularity, extensibility and scaling/HPC. | here |
| D32 | Run settings and orchestration (implements D15): `ConfigMan` is a frozen dataclass with the documented keys (`corepop`, `virtpop`, `etranscv`, `logspath`, `outputpath`); `outputpath` is the output folder itself, default `etdac_outputs`; it checks no files (its old `checker_*` methods read files outside the path policy and were removed). `Scheme(config)` is used in two steps, `prepare_outputs()` then `run(paths)`, so the entry point can open the run log before anything is read. Revised 2026-11-28 by ADR 0007: `outputpath` is removed; the output folder is always `etdac_outputs/` inside the logs folder. | here |
| D33 | Project folder (ADR 0007): the folder with the three list files is the project folder (the current folder when none is given); CSV files in `inputs/` by convention; a run writes only to `etdac_outputs/` inside it; data never lives where the program is installed. Least privilege before the PyPI release: ADR 0004 ends and the data root becomes the project folder itself (step 10a). | ADR 0007 |
| D34 | The command (step 6): exit code 0 on success, 1 for an `InputError`/`OutputError` (one `ERROR:` line, with `--debug` also the traceback), 2 for usage errors; any other exception is a program bug and keeps its traceback. `--verbose`/`--debug` on every mode. `auto` reads a JSON file with a strict schema (exactly `corepop`, `virtpop`, `etranscv`, `logspath`, non-empty strings, `logspath` required; duplicate keys rejected; `outputpath` explained). `check` takes a JSON file only, validates the inputs like a run and does not check the output folder. `qm-etdac-test` checks the calculation in memory only. | here |
| D35 | Messages: paths are shown complete (`untrusted_path`, up to 4096 characters, still escaped); the three inputs are named with the D28 terms (`validation.INPUT_LABELS`). | here |
| D36 | Post-analysis (implements D9): fragments, atom groups and pairs in a JSON file (`config.read_atom_config`; two non-overlapping inclusive ranges, atoms counted from 0 as in the CSV files); `etdac_terms` returns raw sums per sample: A->B, B->A, A->A, B->B, inter = A->B + B->A, intra = A->A + B->B, total, and both directions and their sum for each pair of groups; scaling for plots is left to the user; plots stay outside the package (script in the user docs only); the recommended residues PHE, TYR, TRP and MET are documented. | here |
| D37 | pre-commit hooks are local (`language: system`) and run the ruff and mypy from the hashed lock: one source of versions for the commit check, CI and the terminal; no unhashed downloads; no network at commit time (`docs/development.md`, section 2). | here |
| D38 | One lock for all supported Python versions, compiled on the oldest (3.11) in a separate conda environment; CI checks that it installs and passes on 3.11 and 3.14 and that it matches `pyproject.toml`. A lock compiled on 3.14 pinned numpy 2.5, which needs Python 3.12 (`docs/development.md`, section 2). | here |
| D40 | PyPI publishing (1.2.1): trusted publishing from `.github/workflows/release.yml` on `v*` tags, no stored token; TestPyPI first, PyPI after the maintainer's approval (GitHub environment `pypi`: tags `v*` only, required reviewer, no administrator bypass); the workflow stops unless the tagged commit is on `main` and the tag equals `v` + `__version__`; only the upload jobs get `id-token: write`. 1.2.0 stays a GitHub-only release, because its README (relative links, "not on PyPI yet") would be a broken, permanent PyPI page. | here |
| D41 | Distribution contents (1.2.1): the wheel holds only the package; the source archive holds the package, README, LICENSE and `pyproject.toml` (`MANIFEST.in` prunes the tests, which run from the repository and in CI); the README is also the PyPI page (absolute links; the Mermaid flowchart stays, drawn on GitHub, shown as text on PyPI). | here |

### Hardening (security and robustness)

| ID  | Decision | Record |
|-----|----------|--------|
| D3  | Filesystem policy: strict data root, outputs only in `etdac_outputs/`, nothing overwritten. | ADR 0003 |
| D39 | Data root is the project folder itself (ends D3a): a list file can read only inside the folder that holds it; no lateral movement to sibling folders; `--data-root` unexposed until the HPC work. | ADR 0008 |
| D17 | Input validation: allowlist, fail closed; warnings for populations > 100 % and for MO sums > 100 % (two levels: "at the edge" up to 102.5 %, "beyond rounding tolerance" above). Size limits fixed for now. Required tests (negative + boundary pairs) listed in the ADR. Context-aware output encoding and CSV/formula injection documented as security examples. | ADR 0005 |
| D20 | List-file reading: strict structure, tolerated editing leftovers always reported (BOM, `\r\n`/`\r`, mixed `\n`+`\r\n`, blank lines, spaces inside paths); lone `\r` mixed with other endings, control/invisible characters and duplicate hashes are errors; the whole list is checked before any CSV is opened; format errors point to `docs/input-format.md`. | ADR 0005 |
| D21 | CSV reading in three stages: the bytes are read once (no gap between check and parse: TOCTOU), the raw text is checked (same line rules as list files, plain split on commas, no quoting, no spaces around cells, exact header, unique integer labels, rows as long as the header), and only then pandas parses the checked text exactly as the notebook did. Every problem is an `InputError` naming list file, line, hash and CSV file. | ADR 0005 |
| D22 | Values: numbers must match an explicit pattern before conversion and be finite (no `nan`, `inf`, text, formulas, `1_000`, non-ASCII digits); populations and oscillator strengths >= 0 (`-0.0` accepted); `sym`/`lvl` 1 to 8 ASCII letters; `.5` and `5.` read as 0.5 and 5.0 with one warning per file. | ADR 0005 |
| D23 | Samples are paired by hash, not by position: the three inputs must contain the same set of hashes; a hash is 1 to 64 ASCII letters or digits, unique within a list file. This hash policy is temporary (marked "Temporary hash policy") until multi-file runs are designed. | ADR 0005 |
| D25 | Size limits: list files up to 10 000 entries (10 001 to 10 100: warning to split the samples; more: error) and at most 3 MB; CSV files at most 50 MB; files read with at most limit + 1 bytes; errors name the size policy, not a program error. Fixed in 1.2.0, configurable later. | ADR 0005 |
| D29 | Outputs: a run writes the pair `<stem>.h5` + `<stem>.log` (default stem `data_etdac_matrix`) into `etdac_outputs/`; an existing pair is kept as `<stem>_oldversionN` (highest N + 1, gaps stay, same N for both) with a warning that it may come from another job or system; the `.h5` is written to a temporary file and published with `os.link`, so nothing is ever overwritten; the `.h5` layout is the notebook's, unchanged; `OutputError` for an unusable output location. Added hardening (not essential): symlinked output folder refused, output-name rule, `fsync`, early existence check. | ADR 0003 |

## Plan

Steps 0 to 10b (release 1.2.0) and step 11 (release 1.2.1, the first on PyPI) are done; their plan is in [archive/project-state-1.2.md](archive/project-state-1.2.md). The next plan starts when a task from the Future list is chosen and sized (patch, minor or major).


## Open questions

- None.

## Future (not in 1.2.1)

Grouped by topic, the calculation first.

### First task after 1.2.1 (small, not urgent)

- **Make the work citable: add `CITATION.cff`.** GitHub then shows a "Cite this repository" button (APA, BibTeX). `preferred-citation` points to the 2025 paper (https://doi.org/10.1039/D4CP04615C), so the button gives the paper reference. Optionally connect the repository to Zenodo, so each GitHub release gets its own DOI. Not a priority: done first because the paper is published and the software should point readers to it.
- Small documentation fixes, no release needed (or with the next patch): the README equation does not render on GitHub (math inside a link: move it out of the link, keep the link next to it); the README flowchart shows as Mermaid code on PyPI (accepted in 1.2.1, decision 44(a); an image at an absolute URL would render on both).

### First for the next release: the function of the program and its messages

- **Rotate an earlier result only when a new one is ready (a functional patch, e.g. 1.2.2).** Today a run renames the earlier `data_etdac_matrix.h5`/`.log` to `_oldversionN` first, then opens the run log, then reads the inputs (decision of 5f, ADR 0003). Two effects, found in step 6.3: (1) after a run that fails on its inputs there is no current result, only `_oldversionN` files and the failed run's log, and every failed attempt adds another pair, so a notebook or script that reads the fixed name finds nothing; (2) the WARNING about the rotation reaches the console but not the new run log. No data is lost. Idea: validate the inputs first, or write the run log under a temporary name and rotate only when the new result is published. It changes the output protection (`outputs.py`, the order in `Scheme` and the CLI, about 15 rotation tests, a dated revision of ADR 0003), so it is a design change of its own and not part of the CLI step.
- Complete paths in messages without any injection risk. Since step 6.3 paths are shown complete (`untrusted_path`, up to 4096 characters) and escaped with `repr()`, and every log line goes through `SafeFormatter`; the escaping, not a length cap, is the defence. To think about: show paths relative to the project folder or data root (short, complete, and without the home folder, as in the provenance of ADR 0006); structured log lines (e.g. JSON lines) where a path is a separate, encoded field instead of text inside a sentence; a shell-safe form (`shlex.quote`) for paths the user may copy into a terminal.

- **Fragments describe the core atoms (priority).** The atom ranges of the fragments in the atom configuration (`config.read_atom_config`, step 6b) describe the core atoms, and the core atoms of the core-MO population files (`resA_MOcore*.csv`) should be a subset of those ranges. Documented in 1.2.0, not checked yet. Next: a detailed design with warnings and errors (e.g. a core atom of a sample outside both fragments), which is out of the scope of 1.2.0.

### Science and features

- Retire the notebook reference (`tests/notebook_reference.py`, `tests/test_notebook_equivalence.py`) once a validated release becomes the reference and the method changes; new ADR superseding ADR 0002 (criteria in `docs/development.md`).
- **Decide the numerical reference after the vectorisation.** Today the golden tests compare with the reference HDF5 made by the notebook (loop), within a relative 1e-12, and the vectorised kernel is also checked against the frozen loop (`tests/loop_reference.py`, 1e-14). Options: (a) keep the notebook loop and its reference file as they are (they record the published method and its history); (b) make a validated release (e.g. 1.2.1, vectorised) the new reference: regenerate the golden reference with it, record its version and provenance (ADR 0006), and supersede ADR 0002. Decide together with the retirement criteria in `docs/development.md` ("When to retire the notebook reference").
- A documented way to compare two result files value by value (a short script in the user docs or a `qm-etdac compare` mode, within a stated tolerance): a binary comparison (`diff`, `vimdiff`) always finds differences, because each result carries its own provenance (time, version, input paths) and the vectorised calculation differs from the notebook in the last bits (at most 4.9e-16 relative).
- Rename the `resA_MOcore` / `resB_MOvirt` files. A and B label fragments and are not tied to core or virtual; for now this is documented only.
- Better sample IDs than `f<number>` (e.g. derived from the geometry or a UUID).
- Recommended residues for the post-analysis: PHE, TYR, TRP and MET, the aromatic and sp2 residues that can take part in pi-mediated interactions. Any other residue works technically but is not the scientific purpose; documented in 1.2.0. Later: a WARNING (not an error) when a fragment is named after another residue.

### Scale and HPC

- **Priority 1 for the next release: HPC / cluster architecture.** Allow explicitly
  authorized data roots outside the program's folders (e.g. a project or scratch space on a
  cluster), configured by the user, never guessed. Work stays inside the authorized paths:
  if code or temporary files must move, they go to a temporary working area *inside* the
  same authorized path, never elsewhere. Same philosophy as ADR 0003/0004: least privilege,
  no lateral movement between folders. Needs its own ADR
  (builds on ADR 0008: the default data root is the project folder).
- **Priority 1 for the next release, together with the HPC item: clean up `popmatrices/`.** `popmatrices/newFY_1-26/` does not survive: the notebook data moves to the part of the repository where it belongs, and `popmatrices/` stays only as a pointer (a short README saying where to go instead). Notebook paths that are still active are checked and moved first. This removes the reason for ADR 0004 (the Bigscale list files reaching `../newFY_1-26/`); until then the strict data root of ADR 0007 rejects those list files in the command, not in the notebooks.
- Publishing outputs with hard links (`os.link`) needs a filesystem that supports them (not FAT, not some network mounts); check on cluster filesystems together with the HPC work (ADR 0003).
- Hashes unique across all list files of one system (replaces the temporary hash policy of 1.2.0, ADR 0005). A large system can be split into many list files (e.g. 1 000 000 samples in 100 files); a hash must then be unique across all of them, not only within one list file, and hashes will be longer than the 9 characters recommended now. Needs a revision of ADR 0005 together with the design of multi-file runs.

### Engineering

- One lock per Python version: not needed for now. The single lock, compiled on 3.11, installs and passes on 3.11 and 3.14 (step 9). Revisit if a dependency drops 3.11 or needs version-specific pins.
- Declared minimum versions (pandas >= 2.1, numpy >= 1.26) are untested; CI tests the locked versions (pandas 3.1, numpy 2.4). Testing the minimums needs a second lock.
- `pip-audit` in CI: scan the lock for known vulnerabilities (the hashed lock already pins exact files); useful once releases are regular.
- Rename `newFY_1-26`, then expose `--data-root`: superseded by the `popmatrices/` clean-up (Scale and HPC, priority 1); authorized folders outside the project belong to the HPC design.
- Delete the `workshop_tester` branch (not need it anymore).
- Self-check: a test that gives `run_selfcheck()` a result with wrong atom labels and expects the clear message "atom labels differ" (survivor of the step 6.6 mutation check; without the guard the self-check still fails, but with a `KeyError` traceback). About 8 lines in `tests/test_selfcheck.py`.
- Generic names in code and tests: the test data is Phe–Tyr, the variables are not. Fixtures and variables named after the test system (e.g. `phe_tyr_dir`) change slowly to generic names (e.g. `pairfrag_dir` or `pairmol_dir`; `molfrag1`, `molfrag2` for the two fragments). The data folder `tests/data/phe_tyr/` keeps its name, because it describes the data. Related: the `resA`/`resB` file names (Science and features).
- Code checks beyond the 1.2.0 minimum: ruff rules B and UP, and `ruff format`; mypy with `pandas-stubs` (pinned with pandas) so type checks cover the calculation (about 5 errors to fix); strict mypy; type checks on tests.
- Branch protection: decide whether the owner may still bypass the rule and whether 1 required approval fits a single developer; today I (the owner) bypasses it.
- Unused notebook helpers at the end of `etdac_operations.py` (`selecting_atm_matrix`, `crop_by_loewdin_p`, `cropping_matrix`): keep them as documented, tested operations, or delete them (they stay in the notebooks and in git history).
- Migrate from pip-tools to uv; Docker image; n8n integration.
- Unique output names or IDs instead of the fixed default `data_etdac_matrix` (to discuss).

### Hardening

- Size limits (10 000 list entries, 50 MB per CSV) configurable; fixed values become defaults (ADR 0005). A warning zone for CSV sizes, like the one for list entries (10 001 to 10 100), can be added at the same time.
- Outputs from other jobs or systems in the same output folder: today the program warns and keeps the old result as `_oldversionN`, because it cannot tell whether the result belongs to the same system. A real solution is to discuss, together with unique output IDs: e.g. one output folder per system or job, comparing the provenance of the existing file (ADR 0006 input hashes) with the current run, or refusing to write into a folder that belongs to another system. Partly addressed by ADR 0007 (one output folder per project folder); still open: two runs on the same project folder.
