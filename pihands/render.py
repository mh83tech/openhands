"""Streams OpenHands events to the terminal in a compact, pi-ish way."""

from __future__ import annotations

import sys
from typing import TextIO

from openhands.sdk.event import (
    ActionEvent,
    AgentErrorEvent,
    MessageEvent,
    ObservationEvent,
)
from openhands.sdk.event.conversation_error import ConversationErrorEvent

from pihands.tools import (
    BashAction,
    EditAction,
    ReadAction,
    WriteAction,
)

_COLORS = {
    "dim": "\x1b[2m",
    "red": "\x1b[31m",
    "green": "\x1b[32m",
    "yellow": "\x1b[33m",
    "cyan": "\x1b[36m",
    "bold": "\x1b[1m",
    "reset": "\x1b[0m",
}


class Renderer:
    """Event callback that prints actions, observations and the final reply."""

    def __init__(self, file: TextIO | None = None, color: bool | None = None):
        self.file = file or sys.stdout
        self.color = self.file.isatty() if color is None else color
        self.final_message: str | None = None
        self.error: str | None = None
        self._last_agent_text: str | None = None
        self._finish_action_ids: set[str] = set()

    # -- helpers ---------------------------------------------------------- #
    def _c(self, style: str, text: str) -> str:
        if not self.color:
            return text
        return f"{_COLORS[style]}{text}{_COLORS['reset']}"

    def _print(self, text: str = "") -> None:
        print(text, file=self.file, flush=True)

    def _say(self, text: str) -> None:
        """Record/print the assistant's final message once."""
        text = text.strip()
        if not text or text == self._last_agent_text:
            return
        self._last_agent_text = text
        self.final_message = text
        self._print()
        self._print(f"{self._c('green', '●')} {text}")
        self._print()

    # -- callback --------------------------------------------------------- #
    def __call__(self, event: object) -> None:
        try:
            self._handle(event)
        except Exception:  # never let rendering break a run
            pass

    def _handle(self, event: object) -> None:
        if isinstance(event, ActionEvent):
            self._on_action(event)
        elif isinstance(event, ObservationEvent):
            self._on_observation(event)
        elif isinstance(event, MessageEvent):
            if event.source == "agent":
                text = _message_text(event)
                if text:
                    self._say(text)
        elif isinstance(event, AgentErrorEvent):
            self.error = event.error
            self._print(self._c("red", f"✗ agent error: {event.error}"))
        elif isinstance(event, ConversationErrorEvent):
            self.error = f"{event.code}: {event.detail}"
            self._print(self._c("red", f"✗ {event.code}: {event.detail}"))

    def _on_action(self, event: ActionEvent) -> None:
        a = event.action
        if a is None:
            return
        if type(a).__name__ == "FinishAction":
            self._finish_action_ids.add(event.id)
            msg = getattr(a, "message", "")
            if msg:
                self._say(msg)
            return
        if isinstance(a, BashAction):
            first = a.command.strip().splitlines()[0] if a.command.strip() else ""
            self._print(f"{self._c('cyan', '⏺')} bash: {first[:200]}")
        elif isinstance(a, ReadAction):
            extra = ""
            if a.offset:
                extra = f" (from line {a.offset})"
            self._print(f"{self._c('cyan', '⏺')} read {a.path}{extra}")
        elif isinstance(a, WriteAction):
            self._print(f"{self._c('cyan', '⏺')} write {a.path} ({len(a.content)} chars)")
        elif isinstance(a, EditAction):
            self._print(f"{self._c('cyan', '⏺')} edit {a.path}")
        else:
            self._print(f"{self._c('cyan', '⏺')} {event.tool_name}")

    def _on_observation(self, event: ObservationEvent) -> None:
        # The Finish tool echoes its message back as an observation; skip it.
        if getattr(event, "action_id", None) in self._finish_action_ids:
            return
        obs = event.observation
        text = obs.text or ""
        is_error = bool(getattr(obs, "is_error", False))
        preview_lines = [ln for ln in text.splitlines() if ln.strip()][:4]
        if len(preview_lines) == 0:
            preview_lines = [""]
        for i, line in enumerate(preview_lines):
            if len(line) > 200:
                line = line[:200] + "…"
            prefix = "  ⎿ " if i == 0 else "    "
            style = "red" if is_error else "dim"
            self._print(self._c(style, prefix + line))
        if len(text.splitlines()) > 4:
            rest = len(text.splitlines()) - 4
            self._print(self._c("dim", f"    … {rest} more line{'s' if rest != 1 else ''}"))


def _message_text(event: MessageEvent) -> str:
    content = getattr(event.llm_message, "content", None) or []
    parts = []
    for item in content:
        t = getattr(item, "text", None)
        if t:
            parts.append(t)
    return "\n".join(parts).strip()
