"""pihands CLI: a minimal pi-style REPL over the OpenHands SDK."""

from __future__ import annotations

import argparse
import sys
import time
import uuid
from pathlib import Path

from openhands.sdk import Conversation

from pihands import __version__, sessions
from pihands.agent import (
    list_models,
    load_api_key,
    make_agent,
    make_llm,
    resolve_model,
)
from pihands.render import Renderer

DIM = "\x1b[2m"
BOLD = "\x1b[1m"
CYAN = "\x1b[36m"
YELLOW = "\x1b[33m"
RESET = "\x1b[0m"


def _color(on: bool, code: str, text: str) -> str:
    return f"{code}{text}{RESET}" if on else text


def _fmt_int(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


class App:
    def __init__(self, cwd: Path, api_key: str, args: argparse.Namespace):
        self.cwd = cwd
        self.api_key = api_key
        self.args = args
        self.sdir = sessions.project_dir(cwd)
        self.color = sys.stdout.isatty()
        self.session: sessions.Session | None = None
        self.renderer: Renderer | None = None
        self.conv: Conversation | None = None
        self._open()

    # -- session / conversation management -------------------------------- #
    def _open(self) -> None:
        session: sessions.Session | None = None
        if self.args.resume:
            session = sessions.find(self.cwd, self.args.resume)
            if session is None:
                raise SystemExit(f"pihands: no session matching '{self.args.resume}'")
        elif self.args.continue_:
            session = sessions.latest(self.cwd)
            if session is None:
                raise SystemExit("pihands: no previous session for this folder")
        if session is None:
            now = time.time()
            session = sessions.Session(
                id=sessions.new_id(),
                cwd=str(self.cwd),
                model=resolve_model(self.args.model),
                created=now,
                updated=now,
            )
            sessions.save(self.sdir, session)
        self._attach(session)

    def _attach(self, session: sessions.Session, model: str | None = None) -> None:
        self._close()
        self.session = session
        model = model or session.model or resolve_model(self.args.model)
        llm = make_llm(model, self.api_key)
        agent = make_agent(llm, self.cwd)
        self.renderer = Renderer()
        self.conv = Conversation(
            agent=agent,
            workspace=str(self.cwd),
            persistence_dir=str(self.sdir),
            conversation_id=uuid.UUID(session.id),
            callbacks=[self.renderer],
            visualizer=None,
        )

    def _close(self) -> None:
        if self.conv is not None:
            try:
                self.conv.close()
            except Exception:
                pass
        self.conv = None

    @property
    def model(self) -> str:
        assert self.session is not None
        return self.session.model

    # -- one turn --------------------------------------------------------- #
    def turn(self, text: str) -> bool:
        assert self.conv is not None and self.renderer is not None
        assert self.session is not None
        if not self.session.title:
            sessions.touch(self.sdir, self.session, title=text.strip()[:70])
        self.renderer.error = None
        self.conv.send_message(text)
        try:
            self.conv.run()
        except KeyboardInterrupt:
            print("\n(interrupted)")
            try:
                self.conv.pause()
            except Exception:
                pass
        except Exception as e:
            # e.g. auth / proxy / model errors surface here
            msg = str(e)
            self.renderer.error = msg
            print(self.renderer._c("red", f"✗ {type(e).__name__}: {msg[:500]}"), file=self.renderer.file)
        sessions.touch(self.sdir, self.session)
        self._print_stats()
        return self.renderer.error is None

    def _print_stats(self) -> None:
        assert self.conv is not None
        try:
            m = self.conv.conversation_stats.get_combined_metrics()
            tu = m.accumulated_token_usage
            pin = _fmt_int(tu.prompt_tokens if tu else 0)
            pout = _fmt_int(tu.completion_tokens if tu else 0)
            cost = m.accumulated_cost
            line = f"  {self.model} · ↑{pin} ↓{pout} · ${cost:.4f}"
        except Exception:
            line = f"  {self.model}"
        target = self.renderer.file if self.renderer is not None else sys.stdout
        colored = _color(getattr(self.renderer, "color", self.color), DIM, line)
        print(colored, file=target, flush=True)

    # -- slash commands --------------------------------------------------- #
    def command(self, line: str) -> bool:
        """Handle a slash command. Returns False when the REPL should exit."""
        parts = line.strip().split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        if cmd in ("/exit", "/quit", "/q"):
            return False
        if cmd == "/help":
            self._help()
        elif cmd == "/model":
            self._cmd_model(arg)
        elif cmd == "/models":
            self._cmd_models(arg)
        elif cmd == "/sessions":
            self._cmd_sessions()
        elif cmd == "/resume":
            self._cmd_resume(arg)
        elif cmd == "/new":
            now = time.time()
            s = sessions.Session(
                id=sessions.new_id(),
                cwd=str(self.cwd),
                model=resolve_model(self.args.model),
                created=now,
                updated=now,
            )
            sessions.save(self.sdir, s)
            self._attach(s)
            print(f"new session {s.id[:8]} · {s.model}")
        elif cmd == "/cost":
            self._print_stats()
        else:
            print(f"unknown command {cmd} — try /help")
        return True

    def _help(self) -> None:
        print(
            """commands:
  /help              show this help
  /model [name]      show or switch the model
  /models [filter]   list models available on the OpenHands proxy
  /sessions          list saved sessions for this folder
  /resume <id>       switch to a saved session (id prefix is enough)
  /new               start a fresh session
  /cost              show tokens and cost so far
  /exit              quit
anything else is sent to the agent."""
        )

    def _cmd_model(self, arg: str) -> None:
        assert self.conv is not None and self.session is not None
        if not arg:
            print(f"model: {self.model}")
            return
        # A fresh usage_id is required: the registry is first-write-wins per
        # usage_id, so reusing "agent" would silently keep the old model.
        llm = make_llm(arg, self.api_key, usage_id=f"agent:{arg}")
        self.conv.switch_llm(llm)
        try:
            # If the conversation hasn't started yet it isn't subscribed to the
            # LLM registry, so register the new LLM's metrics with the stats.
            from openhands.sdk import RegistryEvent

            self.conv.state.stats.register_llm(RegistryEvent(llm=llm))
        except Exception:
            pass
        sessions.touch(self.sdir, self.session, model=arg)
        print(f"model switched to {arg}")

    def _cmd_models(self, arg: str) -> None:
        try:
            names = list_models(self.api_key)
        except Exception as e:  # network / auth problems
            print(f"could not fetch models: {e}")
            return
        if arg:
            names = [n for n in names if arg.lower() in n.lower()]
        for n in names:
            mark = " *" if n == self.model else ""
            print(f"  {n}{mark}")

    def _cmd_sessions(self) -> None:
        items = sessions.list_sessions(self.cwd)
        if not items:
            print("no sessions yet")
            return
        for s in items:
            age = _age(s.updated)
            mark = " *" if self.session and s.id == self.session.id else ""
            title = s.title or "(untitled)"
            print(f"  {s.id[:8]}  {age:>6}  {s.model:<34}  {title}{mark}")

    def _cmd_resume(self, arg: str) -> None:
        if not arg:
            print("usage: /resume <id>")
            return
        s = sessions.find(self.cwd, arg)
        if s is None:
            print(f"no session matching {arg}")
            return
        self._attach(s)
        print(f"resumed session {s.id[:8]} · {s.model}")


def _age(ts: float) -> str:
    d = max(0.0, time.time() - ts)
    if d < 60:
        return f"{int(d)}s"
    if d < 3600:
        return f"{int(d // 60)}m"
    if d < 86400:
        return f"{int(d // 3600)}h"
    return f"{int(d // 86400)}d"


# --------------------------------------------------------------------------- #
# entry point
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pihands",
        description="pihands — a minimal pi-style coding agent on the OpenHands SDK.",
    )
    p.add_argument("task", nargs="*", help="task text for a one-shot run")
    p.add_argument("-p", "--prompt", metavar="TASK", help="one-shot task (print final answer)")
    p.add_argument("-f", "--file", metavar="FILE", help="one-shot task read from a file")
    p.add_argument("-m", "--model", help="model id (e.g. claude-sonnet-4-5-20250929)")
    p.add_argument("-c", "--continue", dest="continue_", action="store_true",
                   help="resume the most recent session in this folder")
    p.add_argument("-r", "--resume", metavar="ID", help="resume a session by id prefix")
    p.add_argument("-l", "--list", action="store_true", help="list saved sessions")
    p.add_argument("-V", "--version", action="version", version=f"pihands {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cwd = Path.cwd()

    if args.list:
        items = sessions.list_sessions(cwd)
        if not items:
            print("no sessions for this folder")
            return 0
        for s in items:
            print(f"  {s.id[:8]}  {_age(s.updated):>6}  {s.model:<34}  {s.title or '(untitled)'}")
        return 0

    task: str | None = None
    if args.prompt:
        task = args.prompt
    elif args.file:
        task = Path(args.file).expanduser().read_text(encoding="utf-8")
    elif args.task:
        task = " ".join(args.task)

    api_key = load_api_key()
    app = App(cwd, api_key, args)

    if task is not None:
        # one-shot: progress on stderr (except when stdout is a tty), answer on stdout
        assert app.renderer is not None
        app.renderer.file = sys.stderr
        app.renderer.color = sys.stderr.isatty()
        ok = app.turn(task)
        answer = app.renderer.final_message or ""
        if answer:
            print(answer)
        app._close()
        return 0 if ok else 1

    # interactive REPL
    assert app.renderer is not None
    on = app.color
    print(
        _color(on, BOLD, f"pihands {__version__}")
        + _color(on, DIM, f" · {app.model} · {cwd}")
    )
    print(_color(on, DIM, f"session {app.session.id[:8]} · /help for commands"))
    while True:
        try:
            line = input(_color(on, CYAN, "› "))
        except (EOFError, KeyboardInterrupt):
            print()
            break
        line = line.strip()
        if not line:
            continue
        if line.startswith("/"):
            if not app.command(line):
                break
            continue
        app.turn(line)
    app._close()
    return 0
