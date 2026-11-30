"""
Run settings of an ETDAC calculation: which three list files to read, and where they are.

ConfigMan holds the four settings of a run under the documented keys (the keys of
`qm-etdac auto` JSON files), so `ConfigMan(**settings)` builds it from such a dict:

- corepop: list file of the core-MO population files
- virtpop: list file of the virtual-MO population files
- etranscv: list file of the core-electron transition intensity files
  (oscillator strengths, core to virtual MOs)
- logspath: folder that contains the three list files (the project folder)

The results always go to `etdac_outputs` inside the logs folder (output_dir()); the output
folder is not a setting, so a run cannot write anywhere else (least privilege, ADR 0007).
`outputpath`, a setting of earlier versions, is now an unknown key.

ConfigMan only holds settings; it opens no file. The list files and every file they name
are checked when Controler reads them (path policy, ADR 0003/0008), so there is one place
that decides what may be read. A missing or unknown key is a TypeError from the constructor
(a programming error).

read_config() reads the settings from the JSON file of `qm-etdac auto` with a strict schema
(ADR 0003): a JSON object with exactly the four keys, each a non-empty string; duplicate keys
are rejected, because Python's json would keep the last one silently. Every problem is an
InputError naming the file. Paths in the file are relative to the folder where the command
runs, like command-line arguments.

read_atom_config() reads the fragments and atom groups of the post-analysis from a
JSON file with the same JSON rules: two fragments A and B as inclusive atom ranges
[first, last] that do not overlap, named atom groups (subsets, they may skip atoms) and pairs
of groups. Atom numbers are used exactly as in the input CSV files: counted from 0 (the human
atom number minus 1). Names become column names of the results, so they are restricted to
letters, digits and '_' (no formula-like text such as '=SUM(A1)', ADR 0005).
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from types import MappingProxyType
from typing import Any, NamedTuple

from .errors import DOCS_URL, InputError
from .logging_setup import untrusted, untrusted_path
from .outputs import DEFAULT_OUTPUT_DIR

_CONFIG_HINT = f"(see {DOCS_URL}examplesrun.md, auto mode)"
_ATOM_HINT = f"(see {DOCS_URL}examplesrun.md, post-analysis)"
NAME_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}")


class ListFiles(NamedTuple):
    """The three list files of a run, in the order the calculation uses them."""

    core: Path
    virt: Path
    etrans: Path


@dataclass(frozen=True)
class ConfigMan:
    """The settings of one run; frozen, so they cannot change while the run uses them."""

    corepop: str
    virtpop: str
    etranscv: str
    logspath: str

    def list_files(self) -> ListFiles:
        """The three list files, as paths inside the logs folder (not checked here)."""
        logs = Path(self.logspath)
        return ListFiles(core=logs / self.corepop, virt=logs / self.virtpop, etrans=logs / self.etranscv)

    def output_dir(self) -> Path:
        """The only folder a run writes to: `etdac_outputs` inside the logs folder (ADR 0007)."""
        return Path(self.logspath) / DEFAULT_OUTPUT_DIR


_KEYS = tuple(field.name for field in fields(ConfigMan))


def _keys(names: list[str]) -> str:
    return ", ".join(untrusted(name) for name in names)


def _load_json(path: Path | str, hint: str) -> tuple[str, Any]:
    """Read a JSON file: UTF-8, valid JSON, no duplicate keys; every problem is an InputError."""
    where = untrusted_path(path)
    try:
        data = Path(path).read_bytes()
    except FileNotFoundError:
        raise InputError(f"config file not found: {where}") from None
    except OSError as error:
        raise InputError(f"cannot read config file {where}: {error.strerror}") from None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise InputError(f"{where} is not valid UTF-8 (byte {error.start}) {hint}") from None

    def no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        seen: set[str] = set()
        for key, _ in pairs:
            if key in seen:
                raise InputError(f"{where}: duplicate key {untrusted(key)} {hint}")
            seen.add(key)
        return dict(pairs)

    try:
        return where, json.loads(text, object_pairs_hook=no_duplicates)
    except json.JSONDecodeError as error:
        raise InputError(
            f"{where} is not valid JSON: {error.msg} (line {error.lineno}, column {error.colno}) {hint}"
        ) from None


def _check_keys(where: str, settings: Any, keys: tuple[str, ...], hint: str) -> None:
    """A JSON object with exactly `keys`: unknown and missing keys are listed."""
    if not isinstance(settings, dict):
        raise InputError(f"{where} must be a JSON object with the keys {_keys(list(keys))} {hint}")
    unknown = sorted(set(settings) - set(keys))
    if unknown:
        raise InputError(
            f"{where}: unknown key{'s' if len(unknown) > 1 else ''} {_keys(unknown)}; "
            f"expected {_keys(list(keys))} {hint}"
        )
    missing = sorted(set(keys) - set(settings))
    if missing:
        raise InputError(f"{where}: missing key{'s' if len(missing) > 1 else ''} {_keys(missing)} {hint}")


def read_config(path: Path | str) -> ConfigMan:
    """
    Read the settings of a run from a JSON file (`qm-etdac auto`).

    Raises:
        InputError: the file is missing, not UTF-8 or not JSON; it is not a JSON object;
            a key is unknown, missing or duplicated; a value is not a non-empty string.
    """
    where, settings = _load_json(path, _CONFIG_HINT)
    if isinstance(settings, dict) and "outputpath" in settings:
        raise InputError(
            f"{where}: 'outputpath' is no longer a setting: results go to <logspath>/{DEFAULT_OUTPUT_DIR} "
            f"(ADR 0007); remove the key"
        )
    _check_keys(where, settings, _KEYS, _CONFIG_HINT)
    for key in _KEYS:
        value = settings[key]
        if not isinstance(value, str) or value == "":
            raise InputError(f"{where}: {key!r} must be a non-empty string, found {untrusted(value)} {_CONFIG_HINT}")
    return ConfigMan(**settings)


class Fragment(NamedTuple):
    """One fragment of the system: the atoms first to last, both included."""

    name: str
    first: int
    last: int


@dataclass(frozen=True)
class AtomConfig:
    """
    Fragments and atom groups of the post-analysis (read_atom_config).

    Attributes:
        fragments: the two fragments A and B.
        groups: {name: atoms}, subsets of atoms (e.g. aromatic rings).
        pairs: pairs of group names whose terms are reported in both directions.
    """

    fragments: tuple[Fragment, Fragment]
    groups: Mapping[str, tuple[int, ...]]
    pairs: tuple[tuple[str, str], ...]


_ATOM_KEYS = ("fragments", "groups", "pairs")


def _is_atom(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _check_name(where: str, name: str, used: set[str]) -> None:
    if NAME_PATTERN.fullmatch(name) is None:
        raise InputError(
            f"{where}: invalid name {untrusted(name)}: use 1 to 32 letters, digits or '_', "
            f"starting with a letter {_ATOM_HINT}"
        )
    if name in used:
        raise InputError(
            f"{where}: name {untrusted(name)} is used twice (fragments and groups need distinct names) {_ATOM_HINT}"
        )
    used.add(name)


def read_atom_config(path: Path | str) -> AtomConfig:
    """
    Read the fragments and atom groups of the post-analysis from a JSON file.

    Raises:
        InputError: the JSON rules of read_config, or a rule of the atom configuration
            (two fragments as non-overlapping ranges, groups as non-empty lists of distinct
            atoms, pairs of two different existing groups, valid and distinct names).
    """
    where, settings = _load_json(path, _ATOM_HINT)
    _check_keys(where, settings, _ATOM_KEYS, _ATOM_HINT)
    used: set[str] = set()

    raw_fragments = settings["fragments"]
    if not isinstance(raw_fragments, dict) or len(raw_fragments) != 2:
        raise InputError(f"{where}: 'fragments' must hold exactly two fragments, A and B {_ATOM_HINT}")
    fragments = []
    for name, value in raw_fragments.items():
        _check_name(where, name, used)
        if isinstance(value, list) and not all(_is_atom(atom) for atom in value):
            raise InputError(
                f"{where}: fragment {name!r}: atom numbers are whole numbers >= 0, "
                f"found {untrusted(value)} {_ATOM_HINT}"
            )
        if not isinstance(value, list) or len(value) != 2 or value[0] > value[1]:
            raise InputError(
                f"{where}: fragment {name!r} must be [first, last] with first <= last, "
                f"found {untrusted(value)} {_ATOM_HINT}"
            )
        fragments.append(Fragment(name, value[0], value[1]))
    a, b = fragments
    if a.first <= b.last and b.first <= a.last:
        raise InputError(f"{where}: fragments {a.name!r} and {b.name!r} overlap {_ATOM_HINT}")

    raw_groups = settings["groups"]
    if not isinstance(raw_groups, dict):
        raise InputError(f"{where}: 'groups' must be a JSON object {{name: [atoms]}} {_ATOM_HINT}")
    groups: dict[str, tuple[int, ...]] = {}
    for name, atoms in raw_groups.items():
        _check_name(where, name, used)
        if not isinstance(atoms, list) or not atoms:
            raise InputError(f"{where}: group {name!r} must be a non-empty list of atom numbers {_ATOM_HINT}")
        if not all(_is_atom(atom) for atom in atoms):
            raise InputError(
                f"{where}: group {name!r}: atom numbers are whole numbers >= 0, found {untrusted(atoms)} {_ATOM_HINT}"
            )
        repeated = next((atom for i, atom in enumerate(atoms) if atom in atoms[:i]), None)
        if repeated is not None:
            raise InputError(f"{where}: group {name!r} lists atom {repeated} twice {_ATOM_HINT}")
        groups[name] = tuple(atoms)

    raw_pairs = settings["pairs"]
    if not isinstance(raw_pairs, list):
        raise InputError(f"{where}: 'pairs' must be a list of [group, group] {_ATOM_HINT}")
    pairs: list[tuple[str, str]] = []
    for pair in raw_pairs:
        is_pair = isinstance(pair, list) and len(pair) == 2 and all(isinstance(n, str) for n in pair)
        if not (is_pair and pair[0] != pair[1]):
            raise InputError(f"{where}: each pair must name two different groups, found {untrusted(pair)} {_ATOM_HINT}")
        for name in pair:
            if name not in groups:
                raise InputError(f"{where}: unknown group {untrusted(name)} in 'pairs' {_ATOM_HINT}")
        if any({pair[0], pair[1]} == {first, second} for first, second in pairs):
            raise InputError(f"{where}: pair {_keys(pair)} is listed twice {_ATOM_HINT}")
        pairs.append((pair[0], pair[1]))

    return AtomConfig(fragments=(a, b), groups=MappingProxyType(groups), pairs=tuple(pairs))
