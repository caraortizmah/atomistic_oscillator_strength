"""The `qm-etdac` command (step 6.3: `noauto`; step 6.4: `auto`; step 6.5: `check`).

The tests call cli.main(argv) in the same process, on a copy of the Phe-Tyr folder, so
nothing is written into tests/data/. Console messages go to stderr (captured with capsys).
"""

from __future__ import annotations

import json
import logging
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from conftest import REFERENCE_H5, assert_etdac_equal, read_etdac_h5
from qm_etdac_calculator import Scheme
from qm_etdac_calculator.cli import main
from qm_etdac_calculator.errors import DOCS_URL
from qm_etdac_calculator.logging_setup import PACKAGE_LOGGER

LIST_INPUT = ["--list-input", "resA_MOcore_list.log", "resB_MOvirt_list.log", "corevirt_fosce_AB_list.log"]


@pytest.fixture(autouse=True)
def _reset_package_logger() -> Iterator[None]:
    """main() configures logging (console and run log); close it so tests do not affect each other."""
    yield
    logger = logging.getLogger(PACKAGE_LOGGER)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    logger.setLevel(logging.NOTSET)
    logger.propagate = True


@pytest.fixture
def project(phe_tyr_dir: Path, tmp_path: Path) -> Path:
    copy = tmp_path / "phe_tyr"
    shutil.copytree(phe_tyr_dir, copy, ignore=shutil.ignore_patterns("reference", "etdac_outputs"))  # no demo results
    return copy


def test_help_lists_noauto(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    assert "noauto" in capsys.readouterr().out


@pytest.mark.golden
def test_noauto_writes_the_reference_result_and_the_run_log(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["noauto", *LIST_INPUT, "--paths-inout", str(project)]) == 0
    output = project / "etdac_outputs"
    assert_etdac_equal(read_etdac_h5(output / "data_etdac_matrix.h5"), read_etdac_h5(REFERENCE_H5))
    log = (output / "data_etdac_matrix.log").read_text(encoding="utf-8")
    assert "wrote 52 sample(s)" in log
    assert "data_etdac_matrix.h5" in capsys.readouterr().err  # the result is named on the console


def test_noauto_uses_the_current_folder_when_no_folder_is_given(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(project)
    assert main(["noauto", *LIST_INPUT]) == 0
    assert (project / "etdac_outputs" / "data_etdac_matrix.h5").is_file()


def test_an_input_error_is_one_line_without_traceback(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["noauto", "--list-input", "missing.log", "resB_MOvirt_list.log", "corevirt_fosce_AB_list.log"]
    assert main([*argv, "--paths-inout", str(project)]) == 1
    err = capsys.readouterr().err
    assert "ERROR: list file not found" in err
    assert "Traceback" not in err
    assert not (project / "etdac_outputs" / "data_etdac_matrix.h5").exists()


def test_debug_adds_the_traceback(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["noauto", "--list-input", "missing.log", "resB_MOvirt_list.log", "corevirt_fosce_AB_list.log"]
    assert main([*argv, "--paths-inout", str(project), "--debug"]) == 1
    assert "Traceback" in capsys.readouterr().err


@pytest.mark.parametrize("mode", ["noauto", "check"])
def test_a_program_bug_keeps_its_traceback(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    """Only InputError and OutputError are expected problems (one ERROR line, exit 1).

    Anything else is a bug in the program: it must keep its traceback, never look like a
    mistake in the user's inputs. A wider `except` (e.g. `except Exception`) would print
    "ERROR: <message>" with exit code 1, and the user would search their data for an error
    that is not there.
    """

    def broken(self: Scheme, *args: object) -> None:
        raise RuntimeError("simulated program bug")

    if mode == "noauto":  # the bug is injected where each mode does its work
        monkeypatch.setattr(Scheme, "run", broken)
        argv = ["noauto", *LIST_INPUT, "--paths-inout", str(project)]
    else:
        monkeypatch.setattr(Scheme, "check", broken)
        argv = ["check", str(_config(tmp_path, project))]
    with pytest.raises(RuntimeError, match="simulated program bug"):
        main(argv)


def test_help_points_to_the_plotting_example(capsys: pytest.CaptureFixture[str]) -> None:
    """Plots stay outside the package; the help gives the online page of the script (no docs/ when installed)."""
    with pytest.raises(SystemExit):
        main(["--help"])
    lines = [line.strip() for line in capsys.readouterr().out.splitlines()]
    assert "Plotting a heatmap (section Plotting):" in lines
    assert f"{DOCS_URL}examplesrun.md" in lines  # the link on a line of its own, unbroken


def test_help_lists_auto(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    assert "auto" in capsys.readouterr().out.split("noauto", 1)[1]  # listed besides noauto


def test_auto_runs_from_a_json_file(project: Path, tmp_path: Path) -> None:
    config = tmp_path / "run.json"
    config.write_text(
        json.dumps(
            {
                "corepop": "resA_MOcore_list.log",
                "virtpop": "resB_MOvirt_list.log",
                "etranscv": "corevirt_fosce_AB_list.log",
                "logspath": str(project),
            }
        ),
        encoding="utf-8",
    )
    assert main(["auto", str(config)]) == 0
    assert len(read_etdac_h5(project / "etdac_outputs" / "data_etdac_matrix.h5")) == 52


def test_auto_with_a_broken_json_file_is_one_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = tmp_path / "run.json"
    config.write_text("{", encoding="utf-8")
    assert main(["auto", str(config)]) == 1
    err = capsys.readouterr().err
    assert "ERROR:" in err and "not valid JSON" in err
    assert "Traceback" not in err


def _config(tmp_path: Path, logspath: Path, virtpop: str = "resB_MOvirt_list.log") -> Path:
    path = tmp_path / "check.json"
    settings = {"corepop": "resA_MOcore_list.log", "virtpop": virtpop, "etranscv": "corevirt_fosce_AB_list.log"}
    path.write_text(json.dumps({**settings, "logspath": str(logspath)}), encoding="utf-8")
    return path


def test_help_lists_check(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    assert "check" in capsys.readouterr().out


def test_check_passes_without_writing(project: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(_config(tmp_path, project))]) == 0
    assert "check passed: 52 samples" in capsys.readouterr().err
    assert not (project / "etdac_outputs").exists()


def test_check_with_a_broken_input_is_one_line(
    project: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(_config(tmp_path, project, virtpop="missing.log"))]) == 1
    err = capsys.readouterr().err
    assert "ERROR: list file not found" in err
    assert "Traceback" not in err
    assert not (project / "etdac_outputs").exists()


def test_list_input_is_required(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["noauto"])
    assert exit_info.value.code == 2
    assert "--list-input" in capsys.readouterr().err


def test_an_output_folder_is_rejected_with_an_explanation(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Until step 6.2 the second value of --paths-inout was the output folder (ADR 0007)."""
    with pytest.raises(SystemExit) as exit_info:
        main(["noauto", *LIST_INPUT, "--paths-inout", str(project), str(project / "out")])
    assert exit_info.value.code == 2
    assert "results go to LOGS/etdac_outputs" in capsys.readouterr().err
    assert not (project / "out").exists()
