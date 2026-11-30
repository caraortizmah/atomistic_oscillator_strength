"""
The `qm-etdac` command: runs the ETDAC calculation from the command line.

    qm-etdac noauto --list-input F1 F2 F3 [--paths-inout LOGS] [--verbose | --debug]
    qm-etdac auto CONFIG.json [--verbose | --debug]
    qm-etdac check CONFIG.json [--verbose | --debug]

F1, F2 and F3 are the three list files (core-MO populations, virtual-MO populations,
core-electron transition intensities) inside the project folder LOGS, by default the folder
where the command runs. In auto mode the same settings come from a JSON file
(config.read_config, strict schema). The results go to LOGS/etdac_outputs (ADR 0007).
`check` reads and validates the inputs of a JSON file like a run, but calculates and writes
nothing (no output folder, no run log; Scheme.check).

Order of a run: console logging, settings (ConfigMan), output folder (Scheme.prepare_outputs),
run log next to the results, then Scheme.run. Only this module configures logging (D19).
InputError and OutputError are expected problems: one line on stderr, exit code 1 (with
--debug also the traceback). Usage errors exit with 2 (argparse). Anything else is a program
bug and keeps its traceback.

`qm-etdac-test` runs the built-in self-check (selfcheck.py): a hand-computed sample, in memory.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

from . import __version__
from .config import ConfigMan, read_config
from .errors import DOCS_URL, InputError, OutputError
from .etdac_calculator import Scheme
from .logging_setup import configure_logging
from .selfcheck import run_selfcheck

logger = logging.getLogger(__name__)

_NO_OUTPUT_FOLDER = (
    "the output folder is no longer chosen: results go to LOGS/etdac_outputs (ADR 0007); "
    "give only the folder with the three list files"
)


def _parser() -> tuple[argparse.ArgumentParser, argparse.ArgumentParser]:
    """The command's parser and its noauto subparser (for noauto-specific errors)."""
    common = argparse.ArgumentParser(add_help=False)
    verbosity = common.add_mutually_exclusive_group()
    verbosity.add_argument("--verbose", action="store_true", help="show DEBUG messages on the console")
    verbosity.add_argument("--debug", action="store_true", help="like --verbose, and show tracebacks of errors")

    parser = argparse.ArgumentParser(
        prog="qm-etdac",
        # Raw description and epilog: the links stay on one line each, never broken by wrapping.
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Calculate the electron transition density atomic contribution (ETDAC) matrix\n"
        "of every sample from XAS inputs (https://doi.org/10.1039/D4CP04615C).\n"
        "Input format and project folder:\n"
        f"  {DOCS_URL}input-format.md",
        epilog=f"Plotting a heatmap (section Plotting):\n  {DOCS_URL}examplesrun.md",
    )
    modes = parser.add_subparsers(dest="mode", required=True, metavar="MODE")
    noauto = modes.add_parser(
        "noauto",
        parents=[common],
        help="run with the list files given on the command line",
        usage="qm-etdac noauto --list-input F1 F2 F3 [--paths-inout LOGS] [--verbose | --debug]",
        description="Run the calculation; results go to LOGS/etdac_outputs.",
    )
    noauto.add_argument(
        "--list-input",
        nargs=3,
        required=True,
        metavar=("F1", "F2", "F3"),
        help="list files of the core-MO populations, virtual-MO populations and "
        "core-electron transition intensities, inside LOGS",
    )
    noauto.add_argument(
        "--paths-inout",
        nargs="+",  # one folder; a second value (the old output folder) is rejected with an explanation
        default=["."],
        metavar="LOGS",
        help="project folder with the three list files (default: the current folder)",
    )
    auto = modes.add_parser(
        "auto",
        parents=[common],
        help="run with the settings of a JSON file",
        description="Run the calculation with the settings of a JSON file (keys corepop, virtpop, etranscv, "
        "logspath); results go to <logspath>/etdac_outputs.",
    )
    auto.add_argument("config", metavar="CONFIG.json", help="the JSON file with the settings of the run")
    check = modes.add_parser(
        "check",
        parents=[common],
        help="validate the inputs of a JSON file, without calculating or writing",
        description="Read and validate the inputs named in a JSON file (same file as auto) exactly as a run "
        "would; nothing is calculated or written.",
    )
    check.add_argument("config", metavar="CONFIG.json", help="the JSON file with the settings of the run")
    return parser, noauto


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command; returns the exit code (0 success, 1 input or output problem)."""
    parser, noauto = _parser()
    args = parser.parse_args(argv)
    if args.mode == "noauto" and len(args.paths_inout) > 1:
        noauto.error(_NO_OUTPUT_FOLDER)  # exits with 2

    configure_logging(verbose=args.verbose, debug=args.debug)
    if args.mode == "check":
        return _check(args.config, debug=args.debug)
    try:
        if args.mode == "auto":
            config = read_config(args.config)
        else:
            corepop, virtpop, etranscv = args.list_input
            config = ConfigMan(corepop=corepop, virtpop=virtpop, etranscv=etranscv, logspath=args.paths_inout[0])
        scheme = Scheme(config)
        paths = scheme.prepare_outputs()
        configure_logging(verbose=args.verbose, debug=args.debug, log_file=paths.log)
        scheme.run(paths)
    except (InputError, OutputError) as error:
        logger.error("%s", error, exc_info=args.debug)
        return 1
    logger.info("results: %s (run log: %s)", paths.h5, paths.log.name)
    return 0


def _check(config_file: str, debug: bool) -> int:
    """`qm-etdac check`: validate the inputs; console only, nothing written."""
    try:
        samples = Scheme(read_config(config_file)).check()
    except InputError as error:
        logger.error("%s", error, exc_info=debug)
        return 1
    logger.info("check passed: %d samples, inputs valid; nothing calculated or written", samples)
    return 0


def run_qm_etdac_calculator() -> int:
    """Entry point of the `qm-etdac` console script (pyproject.toml)."""
    return main()


def run_qm_etdac_test() -> int:
    """
    Entry point of the `qm-etdac-test` console script: the built-in self-check (selfcheck.py).

    Returns 0 when a hand-computed sample is reproduced, 1 with the differences otherwise.
    """
    name = f"qm_etdac_calculator {__version__}"
    problems = run_selfcheck()
    if not problems:
        print(f"{name}: self-check passed (a hand-computed sample, 2 core atoms x 2 virtual atoms, reproduced)")
        return 0
    print(f"{name}: self-check FAILED: the calculation does not reproduce a hand-computed sample", file=sys.stderr)
    for problem in problems:
        print(f"  {problem}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["test"]:
        sys.exit(run_qm_etdac_test())  # python -m qm_etdac_calculator.cli test: the self-check
    sys.exit(main())
