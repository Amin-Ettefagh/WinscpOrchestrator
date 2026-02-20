"""Periodic uploader to a remote FTPS folder using WinSCP."""

from __future__ import annotations

import os
import shutil
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox

from ..config import PathsConfig, PorttableUploadConfig, load_porttable_upload
from ..runner import build_open_cmd, run_winscp_script
from ..utils import append_text, ensure_dir, now_ts, safe_remove, write_text


@dataclass
class RuntimeState:
    user: str = ""
    password: str = ""
    source_file: str = ""
    interval_sec: int = 30
    running: bool = False
    paused: bool = False


class App(tk.Tk):
    def __init__(self, paths: PathsConfig, cfg: PorttableUploadConfig):
        super().__init__()
        self.paths = paths
        self.cfg = cfg
        self.state = RuntimeState(interval_sec=cfg.interval_sec)

        self.title("WinSCP Suite - Porttable Upload")
        self.geometry("460x350+200+200")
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

        self.file_label = tk.Label(self, text="No file selected", bg="#141414", fg="#9a9a9a")
        self.file_label.pack(pady=(12, 6))

        tk.Button(self, text="Select File", command=self.select_file).pack()
        tk.Button(self, text="START", command=self.start, bg="#2b2b2b", fg="white", height=2).pack(
            pady=18
        )

    def select_file(self) -> None:
        f = filedialog.askopenfilename()
        if f:
            self.state.source_file = f
            self.file_label.config(text=os.path.basename(f))

    def start(self) -> None:
        self.state.user = self.e_user.get().strip()
        self.state.password = self.e_pass.get().strip()

        if not self.state.user or not self.state.password or not self.state.source_file:
            messagebox.showerror("Upload", "Username, password and file are required.")
            return

        try:
            val = int(self.e_interval.get().strip())
            self.state.interval_sec = val if val > 0 else self.cfg.interval_sec
        except Exception:
            self.state.interval_sec = self.cfg.interval_sec

        if not os.path.isfile(self.paths.winscp_com):
            messagebox.showerror("Upload", f"WinSCP not found:\n{self.paths.winscp_com}")
            return

        self.withdraw()
        self.state.running = True
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self) -> None:
        while self.state.running:
            if not self.state.paused:
                self.sync_once()
            time.sleep(self.state.interval_sec)

    def _norm_remote_folder(self, p: str) -> str:
        if not p:
            return "/"
        p = p.replace("\\", "/")
        if not p.startswith("/"):
            p = "/" + p
        if not p.endswith("/"):
            p = p + "/"
        return p

    def _make_script(self, local_temp_file: str) -> tuple[str, str]:
        remote_folder = self._norm_remote_folder(self.cfg.remote_path)
        remote_full = remote_folder + self.cfg.remote_filename

        script_path = os.path.join(self.paths.temp_dir, "winscp_upload.txt")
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
            f'cd "{remote_folder}"',
            f'put "{local_temp_file}" "{remote_full}"',
            "exit",
        ]
        write_text(script_path, "\n".join(lines) + "\n")
        return script_path, remote_full

    def sync_once(self) -> None:
        try:
            safe_remove([self.paths.process_log])
            local_temp = os.path.join(self.paths.temp_dir, self.cfg.remote_filename)
            ensure_dir(self.paths.temp_dir)
            shutil.copy2(self.state.source_file, local_temp)

            if not os.path.isfile(local_temp):
                append_text(
                    self.paths.history_log,
                    f"[{now_ts()}] ERROR temp file not created: {local_temp}\n\n",
                )
                return

            script_path, remote_full = self._make_script(local_temp)
            run_winscp_script(self.paths.winscp_com, script_path, self.paths.process_log)

            size = os.path.getsize(local_temp)
            append_text(
                self.paths.history_log,
                f"[{now_ts()}] SYNC\n"
                f"SRC: {self.state.source_file}\n"
                f"TMP: {local_temp}\n"
                f"REMOTE: {self.cfg.host}:{remote_full}\n"
                f"SIZE: {size}\n\n",
            )

        except Exception as e:
            append_text(self.paths.history_log, f"[{now_ts()}] ERROR {str(e)}\n\n")


def main(config_path: str = "config.json") -> None:
    if not os.path.isfile(config_path):
        messagebox.showerror("Upload", "config.json not found. Copy config.example.json first.")
        return
    paths, cfg = load_porttable_upload(config_path)
    App(paths, cfg).mainloop()


if __name__ == "__main__":
    main()
