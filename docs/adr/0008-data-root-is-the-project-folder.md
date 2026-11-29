# ADR 0008: The data root is the project folder itself

- Status: accepted
- Date: 2026-11-29
- Supersedes: ADR 0004 (temporary data root: the parent of the project folder)

## Context

ADR 0004 widened the data root to the parent of the project folder, so that the `popmatrices/Bigscale` list files could reach `../newFY_1-26/`. For an installed program run in `/home/user/project`, that parent is the whole home folder: a list file could name files in any sibling folder (lateral movement). ADR 0007 planned to end this before the release.

## Decision

The default data root is the project folder itself, the folder that contains the three list files (`gate_controler.default_data_root`). The rest of the path policy (ADR 0003) is unchanged: relative paths only, resolved against the list file's folder, symlinks followed, whole-component check. `--data-root` stays unexposed; data roots outside the project folder (cluster project or scratch space) are designed with the HPC work and authorized explicitly by the user.

## Consequences

- A list file can name only files inside its project folder; `../` paths to sibling folders are rejected with an `InputError`.
- The calculation is unchanged: the golden tests on `tests/data/phe_tyr/` pass with the same ETDAC values. Only the provenance paths in the `.h5` file are shorter, because they are relative to the project folder (`resA_MOcore_list.log` instead of `phe_tyr/resA_MOcore_list.log`).
- The command rejects the `popmatrices/Bigscale` list files, which point to `../newFY_1-26/`, until `popmatrices/` is cleaned up (Future list, priority 1). The notebooks are not affected: they read their data with their own loader.

## Required tests

- `default_data_root` returns the project folder (`tests/test_controler.py`).
- The golden tests pass with the data root equal to the project folder (`tests/test_scheme.py`, `tests/test_outputs.py`).
