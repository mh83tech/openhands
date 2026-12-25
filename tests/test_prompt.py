"""Prompt guard tests: the proxy needs the exact OpenHands preamble."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pihands.prompt import (  # noqa: E402
    OPENHANDS_PREAMBLE,
    build_system_prompt,
    load_agents_md,
)


def test_preamble_is_exact():
    assert OPENHANDS_PREAMBLE == (
        "You are OpenHands agent, a helpful AI assistant that can interact "
        "with a computer to solve tasks."
    )


def test_prompt_starts_with_preamble_and_is_small(tmp_path):
    prompt = build_system_prompt(tmp_path)
    assert prompt.startswith(OPENHANDS_PREAMBLE + "\n")
    # pi-style budget: under 1,000 tokens, i.e. well under 4,000 chars.
    assert len(prompt) < 2000


def test_agents_md_is_loaded(tmp_path):
    assert load_agents_md(tmp_path) is None
    (tmp_path / "AGENTS.md").write_text("Always run pytest before finishing.")
    prompt = build_system_prompt(tmp_path)
    assert "Always run pytest before finishing." in prompt
    assert prompt.startswith(OPENHANDS_PREAMBLE)
