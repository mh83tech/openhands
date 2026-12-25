# pihands

A minimal, [pi](https://pi.dev)-style terminal coding agent — four tools
(`read`, `write`, `edit`, `bash`), a sub-1,000-token system prompt, saved
sessions — built on the **OpenHands SDK** and powered by the **OpenHands LLM
provider** (Cloud credits at provider rates, no markup).

```
pihands                     # interactive REPL in the current folder
pihands -p "fix the failing test"   # one-shot: progress on stderr, answer on stdout
pihands -c                  # continue the most recent session in this folder
pihands -l                  # list sessions
pihands -m claude-haiku-4-5-20251001    # pick a model
```

## What it is

- **4 tools** — `read` (numbered lines, offset/limit), `write`, `edit` (exact
  string replace, unique unless `replace_all`), `bash` (runs `bash -lc` in the
  working dir, 120 s default timeout). The harness adds the SDK's `finish`
  tool; nothing else.
- **Tiny prompt** — ~260 tokens, plus `AGENTS.md` / `CLAUDE.md` from the
  working folder if present.
- **Sessions** — every run persists under `~/.local/share/pihands/sessions/`
  (keyed by working folder). `-c` resumes the latest; `-r <id>` or
  `/resume <id>` resumes a specific one.
- **REPL commands** — `/help`, `/model [name]`, `/models [filter]`,
  `/sessions`, `/resume <id>`, `/new`, `/cost`, `/exit`.
- **Cost line** after each turn: model · tokens in/out · USD.

## Requirements

- Python 3.12
- An OpenHands LLM API key (from https://app.all-hands.dev → Settings → API
  Keys) saved at `~/.config/openhands/api_key` (chmod 600), or exported as
  `PIHANDS_API_KEY` / `OPENHANDS_API_KEY`.

## Install

```bash
uv tool install --editable ~/Projects/pihands
```

(or `uv sync` inside the project and run `uv run pihands`).

## Config

- Model: `-m/--model`, else `PIHANDS_MODEL`, else `~/.config/pihands/config.json`
  `{"model": "..."}`, else `claude-sonnet-4-5-20250929`.
- Available model ids: `pihands` → `/models` in the REPL (fetched live from
  the OpenHands proxy; ~100 models).

## Design notes

- Built on `openhands-sdk` 1.21.0 + `openhands-tools` 1.21.0 (pinned: the
  OpenHands LLM proxy and SDK are evolving quickly; newer PyPI versions change
  the API). `agent-client-protocol==0.8.1` and `authlib` are pinned/added
  because the SDK imports them but does not declare usable versions.
- The system prompt **must** start with the exact sentence
  `You are OpenHands agent, a helpful AI assistant that can interact with a
  computer to solve tasks.` — the OpenHands LLM proxy rejects requests
  otherwise (`403 Request rejected by proxy policy`). Everything after that
  sentence is ours.
- Uses the SDK's `Agent` + `LocalConversation` with a custom event renderer,
  `visualizer=None` (no Rich dumps), and the `openhands/<model>` provider
  prefix (SDK resolves the proxy base URL itself).

## Tests

```bash
uv run pytest -q        # tool executors: read/write/edit/bash + prompt guard
```
