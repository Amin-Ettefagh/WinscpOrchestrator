"""Configuration loaders for WinSCP Suite."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class PathsConfig:
    winscp_com: str
    process_log: str
    history_log: str
    error_log: str
    temp_dir: str


@dataclass
class SimpleDownloadConfig:
    source: Dict[str, Any]
    destination: Dict[str, Any]


@dataclass
class PorttableDownloadConfig:
    host: str
    port: int
    protocol: str
    remote_file: str
    interval_sec: int


@dataclass
class PorttableUploadConfig:
    host: str
    port: int
    protocol: str
    remote_path: str
    remote_filename: str
    interval_sec: int


@dataclass
class MMRConfig:
    app: Dict[str, Any]
    source: Dict[str, Any]
    upload: Dict[str, Any]


def _resolve(base: str, p: str) -> str:
    if not p:
        return p
    if os.path.isabs(p):
        return p
    return os.path.abspath(os.path.join(base, p))


def load_raw_config(path: str) -> tuple[Dict[str, Any], str]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    base = os.path.dirname(os.path.abspath(path))
    return data, base


def load_paths(data: Dict[str, Any], base: str) -> PathsConfig:
    paths = data.get("paths", {})
    return PathsConfig(
        winscp_com=_resolve(base, paths.get("winscp_com", "./WinSCP/WinSCP.com")),
        process_log=_resolve(base, paths.get("process_log", "process.log")),
        history_log=_resolve(base, paths.get("history_log", "history.log")),
        error_log=_resolve(base, paths.get("error_log", "errors.txt")),
        temp_dir=_resolve(base, paths.get("temp_dir", "temp_files")),
    )


def load_simple_download(path: str) -> tuple[PathsConfig, SimpleDownloadConfig]:
    data, base = load_raw_config(path)
    paths = load_paths(data, base)
    section = data.get("simple_download", {})
    return paths, SimpleDownloadConfig(
        source=section.get("source", {}),
        destination=section.get("destination", {}),
    )


def load_porttable_download(path: str) -> tuple[PathsConfig, PorttableDownloadConfig]:
    data, base = load_raw_config(path)
    paths = load_paths(data, base)
    section = data.get("porttable_download", {})
    return paths, PorttableDownloadConfig(
        host=section.get("host", ""),
        port=int(section.get("port", 993)),
        protocol=section.get("protocol", "explicit"),
        remote_file=section.get("remote_file", "/StatusRU.xlsx"),
        interval_sec=int(section.get("interval_sec", 30)),
    )


def load_porttable_upload(path: str) -> tuple[PathsConfig, PorttableUploadConfig]:
    data, base = load_raw_config(path)
    paths = load_paths(data, base)
    section = data.get("porttable_upload", {})
    return paths, PorttableUploadConfig(
        host=section.get("host", ""),
        port=int(section.get("port", 993)),
        protocol=section.get("protocol", "explicit"),
        remote_path=section.get("remote_path", "/"),
        remote_filename=section.get("remote_filename", "StatusRU.xlsx"),
        interval_sec=int(section.get("interval_sec", 30)),
    )


def load_mmr_transfer(path: str) -> tuple[PathsConfig, MMRConfig]:
    data, base = load_raw_config(path)
    paths = load_paths(data, base)
    section = data.get("mmr_transfer", {})
    return paths, MMRConfig(
        app=section.get("app", {}),
        source=section.get("source", {}),
        upload=section.get("upload", {}),
    )
