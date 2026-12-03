"""Loads siteflip.yaml plus secrets from the environment (or a .env file)."""

from __future__ import annotations

import os
from pathlib import Path

import yaml

DEFAULTS = {
    "me": {},
    "search": {"location": "", "radius_km": 3, "radius_miles": None, "categories": [], "max_businesses": 300},
    "pipeline": {"build_top": 5, "min_score": 35, "preview_base_url": ""},
    "brain": {"backend": "auto", "model": "claude-opus-5-5", "effort": "medium"},
    "sending": {
        "require_approval": True,
        "daily_limit": 20,
        "skip_free_webmail": True,
        "followup_days": [3, 7],
        "smtp": {"host": "", "port": 587, "username": ""},
        "imap": {"host": "", "port": 993, "username": "", "folder": "INBOX"},
    },
    "data_dir": "data",
    "out_dir": "out",
}


def _merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for k, v in (extra or {}).items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load(path: str = "siteflip.yaml") -> dict:
    p = Path(path)
    load_dotenv(p.parent / ".env")
    raw = yaml.safe_load(p.read_text()) if p.exists() else {}
    cfg = _merge(DEFAULTS, raw or {})
    base = p.parent.resolve()
    cfg["data_dir"] = str((base / cfg["data_dir"]).resolve())
    cfg["out_dir"] = str((base / cfg["out_dir"]).resolve())
    if cfg["search"].get("radius_miles"):
        cfg["search"]["radius_km"] = float(cfg["search"]["radius_miles"]) * 1.609
    cfg["_exists"] = p.exists()
    return cfg


def missing_for_sending(cfg: dict) -> list[str]:
    me, s = cfg["me"], cfg["sending"]
    need = []
    for k in ("name", "email", "physical_address"):
        if not me.get(k):
            need.append(f"me.{k}")
    if not s["smtp"].get("host"):
        need.append("sending.smtp.host")
    if not os.environ.get("SITEFLIP_SMTP_PASSWORD"):
        need.append("SITEFLIP_SMTP_PASSWORD (in .env)")
    return need
