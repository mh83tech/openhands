"""The tiny system prompt (pi-style: well under 1,000 tokens).

Note: the OpenHands LLM proxy only accepts requests whose system prompt starts
with the exact sentence below, so it opens the prompt verbatim.
"""

from __future__ import annotations

import platform
from pathlib import Path

OPENHANDS_PREAMBLE = (
    "You are OpenHands agent, a helpful AI assistant that can interact with a "
    "computer to solve tasks."
)

PROMPT = OPENHANDS_PREAMBLE + """

You are pihands, a minimal terminal coding harness. You work directly in the \
user's working directory on this machine and edit real files.

Working directory: {cwd}
OS: {os}

Tools:
- read: view a file with line numbers
- write: create or overwrite a file
- edit: replace an exact string in a file
- bash: run shell commands (rg/grep/find/ls, tests, builds, git)

Rules:
- Read a file before editing it. Never invent file contents.
- Prefer small, targeted edits; verify with tests or commands when possible.
- Explore with bash (rg, ls, git status) instead of guessing.
- You have full access to this machine. Do not run destructive commands the user did not ask for.
- When the task is complete, reply with a short summary of what changed and how you verified it.
- Be concise. No preamble, no filler.
"""


def _os_name() -> str:
    return f"{platform.system()} {platform.release()}".strip()


def load_agents_md(cwd: Path) -> str | None:
    """Load AGENTS.md (or CLAUDE.md) from the working directory, if present."""
    for name in ("AGENTS.md", "CLAUDE.md"):
        p = cwd / name
        if p.is_file():
            try:
                text = p.read_text(encoding="utf-8").strip()
            except OSError:
                continue
            if text:
                return f"\nProject instructions ({name}):\n{text}\n"
    return None


def build_system_prompt(cwd: Path) -> str:
    prompt = PROMPT.format(cwd=str(cwd), os=_os_name())
    extra = load_agents_md(cwd)
    if extra:
        prompt += extra
    return prompt
