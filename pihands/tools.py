"""Minimal pi-style tool set: read, write, edit, bash.

Each tool is an OpenHands SDK ToolDefinition with a tiny schema and a short
description, so the model sees only four tools plus the harness' Finish tool.
"""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Self

from pydantic import Field

from openhands.sdk.tool import (
    Action,
    Observation,
    ToolAnnotations,
    ToolDefinition,
    ToolExecutor,
    register_tool,
)

if TYPE_CHECKING:
    from openhands.sdk.conversation.state import ConversationState

MAX_READ_LINES = 2000
MAX_READ_CHARS = 100_000
MAX_OUTPUT_CHARS = 30_000
DEFAULT_BASH_TIMEOUT = 120.0


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _working_dir(conversation: object | None) -> Path:
    """Return the conversation workspace dir, falling back to the process cwd."""
    ws = getattr(conversation, "workspace", None) if conversation is not None else None
    if ws is not None and getattr(ws, "working_dir", None):
        return Path(ws.working_dir)
    return Path.cwd()


def _resolve(path_str: str, root: Path) -> Path:
    p = Path(path_str).expanduser()
    return p if p.is_absolute() else root / p


def _truncate_middle(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    head = limit // 2
    tail = limit - head
    omitted = len(text) - limit
    return (
        text[:head]
        + f"\n... [{omitted} characters omitted] ...\n"
        + text[-tail:]
    )


# --------------------------------------------------------------------------- #
# read
# --------------------------------------------------------------------------- #
class ReadAction(Action):
    """Read a file with line numbers."""

    path: str = Field(description="File path, relative to the working directory.")
    offset: int | None = Field(
        default=None, description="1-based line number to start from."
    )
    limit: int | None = Field(
        default=None, description="Maximum number of lines to return."
    )


class ReadObservation(Observation):
    """Result of a read call."""


class ReadExecutor(ToolExecutor[ReadAction, ReadObservation]):
    def __call__(
        self, action: ReadAction, conversation: object | None = None
    ) -> ReadObservation:
        root = _working_dir(conversation)
        p = _resolve(action.path, root)
        try:
            if not p.exists():
                return ReadObservation.from_text(
                    text=f"{action.path}: no such file", is_error=True
                )
            if p.is_dir():
                return ReadObservation.from_text(
                    text=f"{action.path}: is a directory", is_error=True
                )
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            return ReadObservation.from_text(
                text=f"{action.path}: {e}", is_error=True
            )

        lines = text.splitlines()
        total = len(lines)
        start = max(0, (action.offset or 1) - 1)
        limit = action.limit or MAX_READ_LINES
        selected = lines[start : start + limit]

        if not selected:
            return ReadObservation.from_text(
                text=f"[{action.path}: {total} lines; nothing at offset {start + 1}]"
            )

        width = len(str(start + len(selected)))
        out_lines: list[str] = []
        used = 0
        shown = 0
        for i, line in enumerate(selected):
            numbered = f"{start + i + 1:>{width}}\t{line}"
            if used + len(numbered) + 1 > MAX_READ_CHARS and shown > 0:
                break
            out_lines.append(numbered)
            used += len(numbered) + 1
            shown += 1

        body = "\n".join(out_lines)
        footer = ""
        last = start + shown
        if last < total:
            footer = (
                f"\n[showing lines {start + 1}-{last} of {total}; "
                f"call read with offset={last + 1} for more]"
            )
        return ReadObservation.from_text(text=body + footer)


READ_DESCRIPTION = (
    "Read a file and return its contents with line numbers. "
    "path is relative to the working directory. Optional offset (1-based line) "
    "and limit (max lines)."
)


class ReadTool(ToolDefinition[ReadAction, ReadObservation]):
    @classmethod
    def create(
        cls, conv_state: "ConversationState | None" = None, **params
    ) -> Sequence[Self]:
        if params:
            raise ValueError("read takes no parameters")
        return [
            cls(
                description=READ_DESCRIPTION,
                action_type=ReadAction,
                observation_type=ReadObservation,
                annotations=ToolAnnotations(
                    title="read",
                    readOnlyHint=True,
                    destructiveHint=False,
                    idempotentHint=True,
                    openWorldHint=False,
                ),
                executor=ReadExecutor(),
            )
        ]


# --------------------------------------------------------------------------- #
# write
# --------------------------------------------------------------------------- #
class WriteAction(Action):
    """Create or overwrite a file."""

    path: str = Field(description="File path, relative to the working directory.")
    content: str = Field(description="Full file content to write.")


class WriteObservation(Observation):
    """Result of a write call."""


class WriteExecutor(ToolExecutor[WriteAction, WriteObservation]):
    def __call__(
        self, action: WriteAction, conversation: object | None = None
    ) -> WriteObservation:
        root = _working_dir(conversation)
        p = _resolve(action.path, root)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(action.content, encoding="utf-8")
        except OSError as e:
            return WriteObservation.from_text(
                text=f"{action.path}: {e}", is_error=True
            )
        return WriteObservation.from_text(
            text=f"Wrote {len(action.content)} characters to {action.path}."
        )


WRITE_DESCRIPTION = (
    "Create or overwrite a file with the given content. Parent directories are "
    "created automatically."
)


class WriteTool(ToolDefinition[WriteAction, WriteObservation]):
    @classmethod
    def create(
        cls, conv_state: "ConversationState | None" = None, **params
    ) -> Sequence[Self]:
        if params:
            raise ValueError("write takes no parameters")
        return [
            cls(
                description=WRITE_DESCRIPTION,
                action_type=WriteAction,
                observation_type=WriteObservation,
                annotations=ToolAnnotations(
                    title="write",
                    readOnlyHint=False,
                    destructiveHint=True,
                    idempotentHint=True,
                    openWorldHint=False,
                ),
                executor=WriteExecutor(),
            )
        ]


# --------------------------------------------------------------------------- #
# edit
# --------------------------------------------------------------------------- #
class EditAction(Action):
    """Replace an exact string in a file."""

    path: str = Field(description="File path, relative to the working directory.")
    old_str: str = Field(
        description="Exact text to find. Must match exactly once unless replace_all is true."
    )
    new_str: str = Field(description="Text to replace old_str with.")
    replace_all: bool = Field(
        default=False, description="Replace every occurrence instead of exactly one."
    )


class EditObservation(Observation):
    """Result of an edit call."""


class EditExecutor(ToolExecutor[EditAction, EditObservation]):
    def __call__(
        self, action: EditAction, conversation: object | None = None
    ) -> EditObservation:
        root = _working_dir(conversation)
        p = _resolve(action.path, root)
        if not action.old_str:
            return EditObservation.from_text(
                text="old_str must not be empty", is_error=True
            )
        try:
            if not p.exists():
                return EditObservation.from_text(
                    text=f"{action.path}: no such file", is_error=True
                )
            text = p.read_text(encoding="utf-8")
        except OSError as e:
            return EditObservation.from_text(
                text=f"{action.path}: {e}", is_error=True
            )

        count = text.count(action.old_str)
        if count == 0:
            return EditObservation.from_text(
                text=(
                    f"old_str not found in {action.path}. "
                    "Read the file first and match its text exactly (including whitespace)."
                ),
                is_error=True,
            )
        if count > 1 and not action.replace_all:
            return EditObservation.from_text(
                text=(
                    f"old_str appears {count} times in {action.path}. "
                    "Include more surrounding context to make it unique, or set replace_all."
                ),
                is_error=True,
            )

        new_text = text.replace(action.old_str, action.new_str)
        try:
            p.write_text(new_text, encoding="utf-8")
        except OSError as e:
            return EditObservation.from_text(
                text=f"{action.path}: {e}", is_error=True
            )
        n = count if action.replace_all else 1
        return EditObservation.from_text(
            text=f"Edited {action.path}: replaced {n} occurrence{'s' if n != 1 else ''}."
        )


EDIT_DESCRIPTION = (
    "Replace old_str with new_str in a file. old_str must match the file text "
    "exactly and occur once, unless replace_all is true."
)


class EditTool(ToolDefinition[EditAction, EditObservation]):
    @classmethod
    def create(
        cls, conv_state: "ConversationState | None" = None, **params
    ) -> Sequence[Self]:
        if params:
            raise ValueError("edit takes no parameters")
        return [
            cls(
                description=EDIT_DESCRIPTION,
                action_type=EditAction,
                observation_type=EditObservation,
                annotations=ToolAnnotations(
                    title="edit",
                    readOnlyHint=False,
                    destructiveHint=True,
                    idempotentHint=False,
                    openWorldHint=False,
                ),
                executor=EditExecutor(),
            )
        ]


# --------------------------------------------------------------------------- #
# bash
# --------------------------------------------------------------------------- #
class BashAction(Action):
    """Run a shell command."""

    command: str = Field(description="Shell command to run with bash.")
    timeout: float | None = Field(
        default=None,
        ge=0,
        description=f"Timeout in seconds (default {int(DEFAULT_BASH_TIMEOUT)}).",
    )


class BashObservation(Observation):
    """Result of a bash call."""


class BashExecutor(ToolExecutor[BashAction, BashObservation]):
    def __call__(
        self, action: BashAction, conversation: object | None = None
    ) -> BashObservation:
        root = _working_dir(conversation)
        timeout = action.timeout or DEFAULT_BASH_TIMEOUT
        try:
            proc = subprocess.run(
                ["bash", "-lc", action.command],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=timeout,
                start_new_session=True,
            )
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or "") + ("\n" + e.stderr if e.stderr else "")
            return BashObservation.from_text(
                text=_truncate_middle(
                    f"timed out after {timeout:g}s\n" + out, MAX_OUTPUT_CHARS
                )
            )
        except OSError as e:
            return BashObservation.from_text(text=f"failed to run bash: {e}")

        out = proc.stdout or ""
        if proc.stderr:
            out += ("\n" if out else "") + proc.stderr
        body = f"exit code: {proc.returncode}\n{_truncate_middle(out, MAX_OUTPUT_CHARS)}"
        return BashObservation.from_text(text=body.rstrip())


BASH_DESCRIPTION = (
    "Run a shell command with bash in the working directory. "
    "Returns exit code, stdout and stderr."
)


class BashTool(ToolDefinition[BashAction, BashObservation]):
    @classmethod
    def create(
        cls, conv_state: "ConversationState | None" = None, **params
    ) -> Sequence[Self]:
        if params:
            raise ValueError("bash takes no parameters")
        return [
            cls(
                description=BASH_DESCRIPTION,
                action_type=BashAction,
                observation_type=BashObservation,
                annotations=ToolAnnotations(
                    title="bash",
                    readOnlyHint=False,
                    destructiveHint=True,
                    idempotentHint=False,
                    openWorldHint=True,
                ),
                executor=BashExecutor(),
            )
        ]


# Register under their short names: read, write, edit, bash
register_tool(ReadTool.name, ReadTool)
register_tool(WriteTool.name, WriteTool)
register_tool(EditTool.name, EditTool)
register_tool(BashTool.name, BashTool)

TOOL_NAMES = (ReadTool.name, WriteTool.name, EditTool.name, BashTool.name)
