"""WinSCP runner helpers."""

from __future__ import annotations

import subprocess
from typing import Iterable

from .utils import write_text


def build_open_cmd(host: str, port: int, user: str, password: str, protocol: str) -> str:
    proto = (protocol or "").strip().lower()
    if proto == "implicit":
        return f"open ftps://{user}:{password}@{host}:{port} -implicit"
    if proto == "explicit":
        return f"open ftpes://{user}:{password}@{host}:{port}"
    raise ValueError(f"Unsupported protocol: {protocol}")


def run_winscp_commands(winscp_com: str, commands: Iterable[str], log_path: str) -> None:
    cmd = [winscp_com, "/console", "/command"] + list(commands) + ["exit"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = (p.stdout or "") + "\n" + (p.stderr or "")
    write_text(log_path, out)
    if p.returncode != 0:
        raise RuntimeError("WinSCP failed. Check the process log for details.")


def run_winscp_script(winscp_com: str, script_path: str, log_path: str) -> None:
    cmd = [winscp_com, "/console", f"/script={script_path}", f"/log={log_path}"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("WinSCP failed. Check the process log for details.")
