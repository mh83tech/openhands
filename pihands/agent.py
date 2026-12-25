"""Wires the OpenHands SDK agent + LLM for pihands."""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

from openhands.sdk import LLM, Agent, Tool
from openhands.tools.preset.default import get_default_condenser

import pihands.tools  # noqa: F401  (registers read/write/edit/bash tools)
from pihands.prompt import build_system_prompt
from pihands.tools import TOOL_NAMES

DEFAULT_MODEL = "claude-sonnet-4-5-20250929"
KEY_FILE = Path.home() / ".config/openhands/api_key"
CONFIG_FILE = Path.home() / ".config/pihands/config.json"
MODELS_URL = "https://llm-proxy.app.all-hands.dev/v1/models"


def load_api_key() -> str:
    for var in ("PIHANDS_API_KEY", "OPENHANDS_API_KEY"):
        v = os.environ.get(var)
        if v and v.strip():
            return v.strip()
    if KEY_FILE.is_file():
        v = KEY_FILE.read_text(encoding="utf-8").strip()
        if v:
            return v
    raise SystemExit(
        "pihands: no OpenHands API key found. Set OPENHANDS_API_KEY or save the "
        f"key in {KEY_FILE}."
    )


def load_config() -> dict:
    if CONFIG_FILE.is_file():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
    return {}


def resolve_model(cli_model: str | None) -> str:
    if cli_model:
        return cli_model
    env = os.environ.get("PIHANDS_MODEL")
    if env:
        return env.strip()
    cfg = load_config().get("model")
    if cfg:
        return str(cfg)
    return DEFAULT_MODEL


def make_llm(model: str, api_key: str, usage_id: str = "agent") -> LLM:
    """OpenHands LLM provider: openhands/<id> routes to the proxy automatically."""
    return LLM(model=f"openhands/{model}", api_key=api_key, usage_id=usage_id)


def make_agent(llm: LLM, cwd: Path) -> Agent:
    condenser_llm = llm.model_copy(update={"usage_id": "condenser"})
    return Agent(
        llm=llm,
        tools=[Tool(name=name) for name in TOOL_NAMES],
        system_prompt=build_system_prompt(cwd),
        include_default_tools=["FinishTool"],
        condenser=get_default_condenser(llm=condenser_llm),
    )


def list_models(api_key: str) -> list[str]:
    """Fetch the model ids the OpenHands proxy serves for this key."""
    req = urllib.request.Request(
        MODELS_URL, headers={"Authorization": f"Bearer {api_key}"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    ids = {
        m["id"]
        for m in data.get("data", [])
        if isinstance(m, dict) and m.get("id")
    }
    return sorted(i for i in ids if not i.startswith("prod/") and i != "critic")
