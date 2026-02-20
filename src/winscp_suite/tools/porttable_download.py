"""Periodic downloader from a remote FTPS file using WinSCP."""

from __future__ import annotations

import os
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox

from ..config import PathsConfig, PorttableDownloadConfig, load_porttable_download
from ..runner import build_open_cmd, run_winscp_script
from ..utils import append_text, ensure_dir, now_ts, safe_remove, write_text


@dataclass
class RuntimeState:
    user: str = ""
    password: str = ""
    dest_folder: str = ""
    interval_sec: int = 30
    running: bool = False
    paused: bool = False


class App(tk.Tk):
    def __init__(self, paths: PathsConfig, cfg: PorttableDownloadConfig):
        super().__init__()
        self.paths = paths
        self.cfg = cfg
        self.state = RuntimeState(interval_sec=cfg.interval_sec)

        self.title("WinSCP Suite - Porttable Download")
        self.geometry("460x360+200+200")
        self.configure(bg="#141414")
        self.resizable(False, False)

        ensure_dir(self.paths.temp_dir)

        tk.Label(self, text="Username", bg="#141414", fg="white").pack(pady=(16, 4))
        self.e_user = tk.Entry(self, bg="#1f1f1f", fg="white", insertbackground="white")
        self.e_user.pack(fill="x", padx=24)

        tk.Label(self, text="Password", bg="#141414", fg="white").pack(pady=(10, 4))
        self.e_pass = tk.Entry(self, show="*", bg="#1f1f1f", fg="white", insertbackground="white")
        self.e_pass.pack(fill="x", padx=24)

        tk.Label(self, text="Interval (seconds)", bg="#141414", fg="white").pack(pady=(10, 4))
        self.e_interval = tk.Entry(self, bg="#1f1f1f", fg="white", insertbackground="white")
        self.e_interval.pack(fill="x", padx=24)
        self.e_interval.insert(0, str(cfg.interval_sec))

        self.folder_label = tk.Label(self, text="No folder selected", bg="#141414", fg="#9a9a9a")
        self.folder_label.pack(pady=(12, 6))

        tk.Button(self, text="Select Folder", command=self.select_folder).pack()
        tk.Button(self, text="START", command=self.start, bg="#2b2b2b", fg="white", height=2).pack(
            pady=18
        )

    def select_folder(self) -> None:
        p = filedialog.askdirectory()
        if p:
            self.state.dest_folder = p
            self.folder_label.config(text=p)

    def start(self) -> None:
        self.state.user = self.e_user.get().strip()
        self.state.password = self.e_pass.get().strip()

        if not self.state.user or not self.state.password or not self.state.dest_folder:
            messagebox.showerror(
                "Download", "Username, password and destination folder are required."
            )
            return

        try:
            val = int(self.e_interval.get().strip())
            self.state.interval_sec = val if val > 0 else self.cfg.interval_sec
        except Exception:
            self.state.interval_sec = self.cfg.interval_sec

        if not os.path.isfile(self.paths.winscp_com):
            messagebox.showerror("Download", f"WinSCP not found:\n{self.paths.winscp_com}")
            return

        self.withdraw()
        self.state.running = True
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self) -> None:
        while self.state.running:
            if not self.state.paused:
                self.sync_once()
            time.sleep(self.state.interval_sec)

    def _make_script(self, local_temp: str) -> str:
        script = os.path.join(self.paths.temp_dir, "winscp_download.txt")
        open_cmd = build_open_cmd(
            self.cfg.host,
            self.cfg.port,
            self.state.user,
            self.state.password,
            self.cfg.protocol,
        )
        lines = [
            "option batch on",
            "option confirm off",
            open_cmd,
            f'get "{self.cfg.remote_file}" "{local_temp}"',
            "exit",
        ]
        write_text(script, "\n".join(lines) + "\n")
        return script

    def sync_once(self) -> None:
        try:
            local_temp = os.path.join(self.paths.temp_dir, os.path.basename(self.cfg.remote_file))
            safe_remove([local_temp, self.paths.process_log])

            script = self._make_script(local_temp)
            run_winscp_script(self.paths.winscp_com, script, self.paths.process_log)

            if os.path.isfile(local_temp):
                dst = os.path.join(self.state.dest_folder, os.path.basename(local_temp))
                os.replace(local_temp, dst)

            append_text(
                self.paths.history_log,
                f"[{now_ts()}] SYNC\n"
                f"REMOTE: {self.cfg.host}:{self.cfg.remote_file}\n"
                f"DST: {self.state.dest_folder}\n\n",
            )
        except Exception as e:
            append_text(self.paths.history_log, f"[{now_ts()}] ERROR {str(e)}\n\n")


def main(config_path: str = "config.json") -> None:
    if not os.path.isfile(config_path):
        messagebox.showerror("Download", "config.json not found. Copy config.example.json first.")
        return
    paths, cfg = load_porttable_download(config_path)
    App(paths, cfg).mainloop()


if __name__ == "__main__":
    main()
