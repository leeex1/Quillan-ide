#!/usr/bin/env python3
"""Resolve a working OpenCode CLI executable across Windows install layouts."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

PS1_TARGET_RE = re.compile(r'^\s*&\s+"([^"]+)"', re.MULTILINE)
CMD_TARGET_RE = re.compile(
    r'^\s*"?([A-Za-z]:\\[^"\r\n]+\.exe)"?', re.MULTILINE | re.IGNORECASE
)
CANDIDATE_NAMES = ("opencode", "opencode.cmd", "opencode.exe", "opencode.ps1")


def _unique(paths: list[Path]) -> list[Path]:
    seen: set[str] = set()
    out: list[Path] = []
    for path in paths:
        key = str(path).lower()
        if key not in seen:
            seen.add(key)
            out.append(path)
    return out


def _target_from_script(path: Path) -> Path | None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    pattern = PS1_TARGET_RE if path.suffix.lower() == ".ps1" else CMD_TARGET_RE
    match = pattern.search(text)
    if not match:
        return None
    target = Path(match.group(1)).expanduser()
    return target if target.is_file() else None


def _works(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        proc = subprocess.run(
            [str(path), "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def find_opencode() -> Path | None:
    """Return a working directly executable OpenCode CLI path, or None."""
    candidates: list[Path] = []

    env_path = os.environ.get("OPENCODE_BIN")
    if env_path:
        candidates.append(Path(env_path).expanduser())

    for name in CANDIDATE_NAMES:
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))

    home = Path.home()
    candidates.extend(
        [
            home / "AppData" / "Roaming" / "npm" / "opencode.cmd",
            home / ".local" / "bin" / "opencode.ps1",
            home / ".local" / "bin" / "opencode.cmd",
        ]
    )

    cli_roots = [
        home / "AppData" / "Roaming" / "ai.opencode.desktop" / "cli",
        home / "AppData" / "Local" / "ai.opencode.desktop" / "cli",
        home / "AppData" / "Local" / "Programs" / "ai.opencode.desktop",
    ]
    for root in cli_roots:
        if root.is_dir():
            candidates.extend(sorted(root.glob("*/opencode-cli.exe"), reverse=True))
            direct = root / "opencode-cli.exe"
            if direct.is_file():
                candidates.append(direct)

    npm_root = home / "AppData" / "Roaming" / "npm" / "node_modules" / "opencode-ai"
    for exe in npm_root.rglob("opencode.exe") if npm_root.is_dir() else []:
        candidates.append(exe)

    for candidate in _unique(candidates):
        if candidate.suffix.lower() in {".ps1", ".cmd", ".bat"}:
            resolved = _target_from_script(candidate)
            if resolved is not None and _works(resolved):
                return resolved
            continue
        if _works(candidate):
            return candidate
    return None


def require_opencode() -> Path:
    """Return a working OpenCode CLI path or raise an actionable error."""
    found = find_opencode()
    if found is None:
        raise FileNotFoundError(
            "Working OpenCode CLI not found. Install OpenCode or set OPENCODE_BIN to a working executable path."
        )
    return found
