# Project state archive: release 1.2 (1.2.0 and 1.2.1)

Moved unchanged from `docs/project-state.md` on 2026-11-30 (steps 0 to 10b) and 2026-12-01 (step 11, ticked when 1.2.1 was published), so that file shows only the current state. Nothing here is lost or rewritten: the current state, the decisions in force and the Future list stay in [project-state.md](../project-state.md); the full history is also in git, the reasons in the [ADRs](../adr/), and the changes for users in the [CHANGELOG](../../CHANGELOG.md).

## Where we were: the 1.2.0 work

- The packaging plan is agreed. Steps 0–5 are committed; step 5 was split into 5a–5f: 5a (calculation), 5b (logging), 5c (reading inputs with the path policy), 5d (input validation), 5e (writing outputs with provenance) and 5f (run settings `ConfigMan`, orchestration `Scheme`, shell call removed from `bin/manager_etdac.py`). Step 6 (the command, 6.1-6.7) and step 6b (the post-analysis, 6b.1-6b.3) are committed too: `pytest` gives 394 passed, including five golden tests (calculation only, writer, `Scheme`, command, post-analysis terms). Step 7 (vectorised `etdac_matrix`, the loop kept as a frozen test reference) step 8 (ruff, mypy, pre-commit) and step 9 (CI on Python 3.11 and 3.14) are committed too. Step 10 (docs) and step 10a (purpose audit, data root = project folder) are committed too. Step 10b: release 1.2.0 (tag `v1.2.0`). Next: release 1.2.1, the first release on PyPI (step 11), then the Future list, priority 1 first.

## Target for 1.2.0

The repo installs cleanly, tests are green and lint is clean, and a stranger can run it from the README. That means: PEP 621 `pyproject.toml`, `src/` layout, hashed lock file, ruff + mypy + pytest + pre-commit, GitHub Actions CI gating on them, a README under one page, and a CHANGELOG.

## Decisions no longer in force

| ID  | Decision | Record |
|-----|----------|--------|
| D3a | Default data root temporarily widened to the parent of the logs folder (rule stays strict) until `newFY_1-26` is renamed; ends before the PyPI release (ADR 0007). Ended in step 10a: superseded by ADR 0008 (D39). | ADR 0004 |

## Plan of 1.2.0 (steps 0 to 10b)

- [x] 0. Docs scaffolding: project-state, ADRs, CHANGELOG, private notes
- [x] 0b. ADR 0004: temporary parent-folder data root
- [x] 1. Hygiene: `.gitignore` venv patterns; delete `setup.py` and `requirements.txt`
- [x] 2. `pyproject.toml`: runtime deps, Python >= 3.11, single-source version; pip-tools lock; dev environment walkthrough; fix the "This installs" list in `docs/installation.md`
- [x] 3. `git mv` package into `src/` (pure move)
- [x] 4. Tests (red): hand-computed, notebook-equivalence, golden (Phe–Tyr data committed in `tests/data/phe_tyr/`)
- [x] 5. Core, in small diffs (one commit per bullet):
  - [x] 5a. Calculation: `etdac_operations.py` rewritten (`etdac_matrix`, `Operations.etdac_batch`, `return_transition`); `__init__.py` imports only working modules; 20 tests green
  - [x] 5b. Logging foundation (`logging_setup.py`: levels, log file, `untrusted()`, `SafeFormatter`); "non-contributing core MOs removed" report and run summary in `etdac_batch`; "Logging and debugging" in `docs/development.md`
  - [x] 5c. Reading inputs: `errors.InputError`; `parse_list_file` (strict format, tolerated leftovers reported); `Controler` + `default_data_root` (path policy, ADR 0003/0004); `load_dict_data` (whole list checked, duplicates rejected, then CSVs read; reproduces the notebook loader on 52 samples); `docs/input-format.md`
  - [x] 5d. Input validation (ADR 0005): hash pattern and the same hashes in all three inputs; CSV read in three stages (bytes once, raw text checked, then parsed) with structure and value rules; population warnings; size limits; the hash policy marked temporary; 241 tests green
  - [x] 5e. Writing outputs (ADR 0003/0006): `prepare_outputs` (output folder, `.h5` + `.log` pair, `_oldversionN` rotation with a warning), `write_etdac_h5` (notebook layout, temporary file published with `os.link`, never overwrites), provenance (`Controler.inputs_read`, file attributes); second golden test end to end through the package; 297 tests green
  - [x] 5f. Run settings and orchestration (D32): `ConfigMan` as frozen settings (`checker_*` removed); shell call (`mkdir -p` with `shell=True`, CWE-78) removed from `bin/manager_etdac.py`, whole-code check left to ruff `S` in step 8; `Scheme` (`prepare_outputs()`, `run(paths)`) replaces the notebook leftovers of `etdac_calculator.py` (`gate_controler.py` had none left); golden test end to end through `Scheme`; README example uses it; 312 tests green
- [x] Documentation for two audiences (after 5e): README with a user flowchart; `docs/input-format.md` and `docs/installation.md` for users; `docs/development.md` for developers (architecture, setup, tests, debugging, hardening, scaling; four flowcharts); ADR 0005 marked as a developer document; this file grouped by topic
- [x] 6. CLI as documented, inside the package (one commit per bullet; numbered 6.x because 6b is taken)
  - [x] 6.1. A logs folder that does not exist gives an `InputError` from `default_data_root` instead of a bare `FileNotFoundError` (found in 5f)
  - [x] 6.2. Project folder (D33, ADR 0007): a run writes only to `etdac_outputs/` inside the logs folder; `outputpath` removed; "Project folder" in `docs/input-format.md`; `.gitignore` ignores `etdac_outputs/`
  - [x] 6.3. `qm-etdac noauto --list-input F1 F2 F3 [--paths-inout LOGS]` (current folder when no folder is given), `--verbose`/`--debug`, one-line errors for `InputError`/`OutputError`, program bugs keep their traceback; `docs/examplesrun.md` noauto section. Follow-ups: paths in messages shown complete (`untrusted_path`); tests isolated from demo results in `tests/data/`
  - [x] 6.4. `qm-etdac auto <json>`: `config.read_config` with a strict schema (unknown, missing and duplicate keys, non-string values, invalid JSON are `InputError`; an old `outputpath` key is explained); `examplesrun.md` auto section with an example JSON
  - [x] 6.5. `qm-etdac check <json>`: `Scheme.check()` reads and validates the inputs like a run, calculates and writes nothing; the three inputs named with the D28 terms (`validation.INPUT_LABELS`)
  - [x] 6.6. `qm-etdac-test`: built-in self-check (`selfcheck.py`, one hand-computed sample in memory, no files); `subprocess` no longer used in the package
  - [x] 6.7. Checkpoint (this file, test map in `docs/development.md`, private notes)
- [x] 6b. `etdac_editprinter` as functions; atom-range config (D36)
  - [x] 6b.1. `config.read_atom_config`: fragments, groups and pairs from a JSON file (example `tests/data/phe_tyr/atom_groups.json`); one JSON reader shared with `read_config`
  - [x] 6b.2. `etdac_terms` and `fragment_sum` in `etdac_editprinter.py`; checked against the notebook loop (frozen in `tests/editprinter_reference.py`) on 52 samples; `crop_heatmap_byatm` removed
  - [x] 6b.3. User docs: post-analysis and plotting sections in `docs/examplesrun.md`, example heatmap `docs/images/etdac_heatmap_f13.png`; `--help` points to the plotting section; checkpoint
- [x] 7. Vectorised `etdac_matrix` (was `ts_psb_acore_bvirt`; spec + failing test provided): matrix products; the loop kept as a frozen test reference at 1e-14; golden test at rtol 1e-12 (ADR 0002 revision); `docs/performance-and-scale.md`
- [x] 8. ruff (E, F, W, I, S; line length 120; bin excluded), mypy on src (pandas and h5py imports ignored, one cast), pre-commit with local hooks running the locked tools (D37); the S rules found nothing in the package
- [x] 9. GitHub Actions CI (D38): Python 3.11 and 3.14; locked install, lock check, ruff, mypy, pytest with the golden tests, build + twine check (3.11); read-only token, actions pinned to commit SHAs. Branch protection on `main` now requires both CI jobs.
- [x] 10. Docs cleanup: `docs/examplesrun.md` for the finished CLI, README "Run" section switched to the command, CHANGELOG ordered with calculation changes first. (The resA/resB naming note, the uninstall note and the empty installation sections were done in the documentation split.)
- [x] 10a. Purpose audit (D31): module docstrings open with their role in the calculation, step history removed; user docs need no developer docs (checked); developer docs cover security (section 5), modularity (section 1) and scaling/HPC (section 6); ADR 0004 ended, data root = project folder (D39, ADR 0008), golden values unchanged; `bin/manager_etdac.py` deleted. Not published to PyPI in 1.2.0 (Future); unused notebook helpers kept (Future).
- [x] 10b. Release 1.2.0, after the 10a audit (decision 32 of step 10): version `1.2.0` in `__init__.py` and in the self-check line of `docs/examplesrun.md`; CHANGELOG `[Unreleased]` -> `[1.2.0] - date`; tag `v1.2.0` and GitHub release.

## Plan of 1.2.1 (step 11, the first release on PyPI)

- [x] 11. Release 1.2.1, the first release on PyPI (a patch: packaging and documentation, the calculation unchanged; D40, D41)
  - [x] 11a. Accounts and trust: PyPI and TestPyPI accounts with two-factor authentication; the name `qm-etdac-calculator` checked free on both; pending trusted publishers on both (repository, workflow `release.yml`, environments `testpypi` and `pypi`); GitHub environments `testpypi` and `pypi` (`pypi`: required reviewer, tags `v*` only, no administrator bypass)
  - [x] 11b. Repository changes: README as PyPI page (absolute links, `pip install qm-etdac-calculator`), `docs/installation.md`, `MANIFEST.in` (source archive without tests), `.github/workflows/release.yml`, `docs/development.md` (releasing), version 1.2.1, CHANGELOG `[1.2.1]`
  - [x] 11c. Release: tag `v1.2.1` after green CI; check TestPyPI (page, install, `qm-etdac-test`); approve the PyPI job; check PyPI; GitHub release (published 2026-11-30)
