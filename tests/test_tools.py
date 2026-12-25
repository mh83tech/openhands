"""Unit tests for the pihands read/write/edit/bash tool executors."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pihands.tools import (  # noqa: E402
    BashAction,
    BashExecutor,
    EditAction,
    EditExecutor,
    ReadAction,
    ReadExecutor,
    WriteAction,
    WriteExecutor,
)


def conv(root: Path):
    return SimpleNamespace(workspace=SimpleNamespace(working_dir=str(root)))


def test_write_then_read(tmp_path):
    c = conv(tmp_path)
    obs = WriteExecutor()(WriteAction(path="sub/hello.txt", content="one\ntwo\nthree\n"), c)
    assert not obs.is_error

    obs = ReadExecutor()(ReadAction(path="sub/hello.txt"), c)
    assert not obs.is_error
    assert obs.text == "1\tone\n2\ttwo\n3\tthree"


def test_read_offset_limit(tmp_path):
    (tmp_path / "f.txt").write_text("\n".join(f"line {i}" for i in range(1, 11)))
    obs = ReadExecutor()(ReadAction(path="f.txt", offset=3, limit=2), conv(tmp_path))
    assert obs.text.startswith("3\tline 3\n4\tline 4")
    assert "offset=5" in obs.text


def test_read_missing_file_is_error(tmp_path):
    obs = ReadExecutor()(ReadAction(path="nope.txt"), conv(tmp_path))
    assert obs.is_error
    assert "no such file" in obs.text


def test_edit_replaces_unique_match(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\ny = 2\n")
    obs = EditExecutor()(EditAction(path="a.py", old_str="x = 1", new_str="x = 42"), conv(tmp_path))
    assert not obs.is_error
    assert (tmp_path / "a.py").read_text() == "x = 42\ny = 2\n"


def test_edit_requires_uniqueness(tmp_path):
    (tmp_path / "a.txt").write_text("aa\naa\n")
    obs = EditExecutor()(EditAction(path="a.txt", old_str="aa", new_str="bb"), conv(tmp_path))
    assert obs.is_error
    assert "2 times" in obs.text

    obs = EditExecutor()(
        EditAction(path="a.txt", old_str="aa", new_str="bb", replace_all=True), conv(tmp_path)
    )
    assert not obs.is_error
    assert (tmp_path / "a.txt").read_text() == "bb\nbb\n"


def test_edit_not_found(tmp_path):
    (tmp_path / "a.txt").write_text("hello\n")
    obs = EditExecutor()(EditAction(path="a.txt", old_str="zzz", new_str="y"), conv(tmp_path))
    assert obs.is_error
    assert "not found" in obs.text


def test_bash_runs_in_working_dir(tmp_path):
    obs = BashExecutor()(BashAction(command="pwd && echo hi"), conv(tmp_path))
    assert "exit code: 0" in obs.text
    assert str(tmp_path.resolve()) in obs.text
    assert "hi" in obs.text


def test_bash_nonzero_exit(tmp_path):
    obs = BashExecutor()(BashAction(command="echo oops >&2; exit 3"), conv(tmp_path))
    assert "exit code: 3" in obs.text
    assert "oops" in obs.text


def test_bash_timeout(tmp_path):
    obs = BashExecutor()(BashAction(command="sleep 5", timeout=1), conv(tmp_path))
    assert "timed out" in obs.text
