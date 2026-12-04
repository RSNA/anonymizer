"""Smoke: eval.midi_b CLI entrypoints resolve without product imports."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from eval.midi_b.cli import build_parser, main


def test_build_parser_has_validate_test_score() -> None:
    parser = build_parser()
    # Subparsers are required; help alone should exit 0 via argparse when --help.
    with pytest.raises(SystemExit) as exc:
        parser.parse_args(["--help"])
    assert exc.value.code == 0


def test_main_score_missing_run_dir(tmp_path) -> None:
    missing = tmp_path / "no_such_run"
    with pytest.raises(FileNotFoundError):
        main(["score", str(missing)])


def test_ner_probe_runs_module_in_subprocess(tmp_path) -> None:
    csv_path = tmp_path / "run" / "disc.csv"
    csv_path.parent.mkdir()
    csv_path.write_text("index\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    done = subprocess.CompletedProcess(args=[], returncode=3)
    with patch("eval.midi_b.cli.subprocess.run", return_value=done) as run:
        rc = main(["ner-probe", str(csv_path), "--out-dir", str(out_dir), "--limit", "7"])
    assert rc == 3
    assert run.call_args.args[0] == [
        sys.executable,
        "-m",
        "prototyping.midi_b.ner_presentation_probe",
        f"--out-dir={out_dir}",
        "--limit",
        "7",
        "--",
        str(csv_path),
    ]
    assert not run.call_args.kwargs.get("shell")


def test_ner_probe_default_out_dir_and_verbose(tmp_path) -> None:
    csv_path = tmp_path / "run" / "disc.csv"
    csv_path.parent.mkdir()
    csv_path.write_text("index\n", encoding="utf-8")
    done = subprocess.CompletedProcess(args=[], returncode=0)
    with patch("eval.midi_b.cli.subprocess.run", return_value=done) as run:
        rc = main(["-v", "ner-probe", str(csv_path)])
    assert rc == 0
    assert run.call_args.args[0] == [
        sys.executable,
        "-m",
        "prototyping.midi_b.ner_presentation_probe",
        f"--out-dir={csv_path.parent / 'ner_presentation_probe'}",
        "--limit",
        "200",
        "--verbose",
        "--",
        str(csv_path),
    ]


def test_ner_probe_needs_source_checkout(tmp_path, monkeypatch) -> None:
    csv_path = tmp_path / "disc.csv"
    csv_path.write_text("index\n", encoding="utf-8")
    asked: list[str] = []
    monkeypatch.setattr("eval.midi_b.cli.importlib.util.find_spec", lambda name, package=None: asked.append(name))
    with patch("eval.midi_b.cli.subprocess.run") as run, pytest.raises(SystemExit) as exc:
        main(["ner-probe", str(csv_path)])
    assert "needs a source checkout" in str(exc.value)
    assert asked == ["prototyping"]
    run.assert_not_called()


def test_ner_probe_module_help_runs_unmocked() -> None:
    src = Path(__file__).resolve().parents[3] / "src"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [str(src), os.environ.get("PYTHONPATH")]))}
    done = subprocess.run(
        [sys.executable, "-m", "prototyping.midi_b.ner_presentation_probe", "--help"],
        env=env,
        cwd=src.parent,  # tests/conftest.py chdirs into src/anonymizer, which would shadow the package
        capture_output=True,
        check=False,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr.decode(errors="replace")
    assert b"--verbose" in done.stdout
