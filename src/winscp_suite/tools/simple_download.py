"""Single-file downloader via WinSCP (FTPS/FTPES)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from ..config import PathsConfig, SimpleDownloadConfig, load_simple_download
from ..runner import build_open_cmd, run_winscp_commands
from ..utils import ensure_dir


@dataclass
class SourceConfig:
    host: str
    port: int
    user: str
    password: str
    protocol: str
    remote_path: str
    file_name: str


@dataclass
class DestinationConfig:
    local_path: str
    rename_if_exists: bool


def _to_source(raw: dict) -> SourceConfig:
    return SourceConfig(
        host=raw.get("host", ""),
        port=int(raw.get("port", 993)),
        user=raw.get("user", ""),
        password=raw.get("password", ""),
        protocol=raw.get("protocol", "explicit"),
        remote_path=raw.get("remote_path", "/"),
        file_name=raw.get("file_name", ""),
    )


def _to_dest(raw: dict) -> DestinationConfig:
    return DestinationConfig(
        local_path=raw.get("local_path", "./downloads"),
        rename_if_exists=bool(raw.get("rename_if_exists", True)),
    )


def _make_unique_name(path: str) -> str:
    base, ext = os.path.splitext(path)
    for i in range(1, 1000):
        candidate = f"{base}_{i}{ext}"
        if not os.path.exists(candidate):
            return candidate
    raise RuntimeError("Unable to generate a unique filename")


def download_file(paths: PathsConfig, cfg: SimpleDownloadConfig) -> None:
    src = _to_source(cfg.source)
    dst = _to_dest(cfg.destination)

    ensure_dir(dst.local_path)
    target = os.path.join(dst.local_path, src.file_name)
    if os.path.exists(target) and dst.rename_if_exists:
        os.rename(target, _make_unique_name(target))

    open_cmd = build_open_cmd(src.host, src.port, src.user, src.password, src.protocol)
    commands = [
        open_cmd,
        f'cd "{src.remote_path}"',
        f'get "{src.file_name}" "{dst.local_path}"',
    ]
    run_winscp_commands(paths.winscp_com, commands, paths.process_log)


def main(config_path: str = "config.json") -> None:
    paths, cfg = load_simple_download(config_path)
    download_file(paths, cfg)
    print("Download complete")


if __name__ == "__main__":
    main()
