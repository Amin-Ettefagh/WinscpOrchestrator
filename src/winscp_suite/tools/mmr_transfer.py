"""PortableTransfer MMR - Sync between remote FTPS endpoints using WinSCP.

Features:
- Periodic sync from source -> local -> destination
- Drag-and-drop to copy into "Others" folder
- Minimal floating UI
"""

from __future__ import annotations

import os
import shutil
import sys
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox
from typing import Callable, Dict

from ..config import PathsConfig, load_mmr_transfer
from ..runner import build_open_cmd, run_winscp_commands
from ..utils import append_text, ensure_dir, now_ts

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    DND_OK = True
except Exception:
    DND_OK = False


@dataclass
class AppConfig:
    app: Dict
    source: Dict
    upload: Dict


BASE_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))


def append_error(path: str, context: str, err_text: str) -> None:
    append_text(path, f"[{now_ts()}] {context}\n{err_text}\n\n")


def _build_open_cmd(section: Dict) -> str:
    return build_open_cmd(
        section.get("host", ""),
        int(section.get("port", 993)),
        section.get("user", ""),
        section.get("password", ""),
        section.get("protocol", "explicit"),
    )


class SyncEngine:
    def __init__(
        self, paths: PathsConfig, cfg: AppConfig, ui_cb: Callable[[str], None] | None = None
    ):
        self.paths = paths
        self.cfg = cfg
        self.ui_cb = ui_cb or (lambda s: None)
        self.interval = int(cfg.app.get("default_interval_sec", 30))
        self.stop_flag = threading.Event()
        self.pause_flag = threading.Event()
        self.lock = threading.Lock()

        self.process_log = paths.process_log
        self.error_log = paths.error_log
        self.winscp_com = paths.winscp_com

        self.files_dir_name = cfg.source.get("folder_name") or "Files"
        self.local_files_dir = os.path.join(BASE_DIR, self.files_dir_name)
        self.local_others_dir = os.path.join(BASE_DIR, "Others")

        ensure_dir(self.local_files_dir)
        ensure_dir(self.local_others_dir)

    def set_interval(self, sec: int) -> None:
        self.interval = max(1, int(sec))

    def _winscp_run(self, commands: list[str]) -> None:
        if not os.path.isfile(self.winscp_com):
            raise RuntimeError(f"WinSCP not found: {self.winscp_com}")
        run_winscp_commands(self.winscp_com, commands, self.process_log)

    def _sync_source_to_local(self) -> None:
        src = self.cfg.source
        open_src = _build_open_cmd(src)
        remote_path = src.get("remote_path") or "/"

        cmds = [
            open_src,
            f'cd "{remote_path}"',
            f'synchronize local -mirror -delete "{self.local_files_dir}"',
        ]
        self._winscp_run(cmds)

    def _ensure_remote_dir(self, open_cmd: str, remote_dir: str) -> None:
        remote_dir = remote_dir or "/"
        cmds = [open_cmd, f'mkdir "{remote_dir}"']
        try:
            self._winscp_run(cmds)
        except Exception:
            pass

    def _sync_local_to_dest(self) -> None:
        dst = self.cfg.upload
        open_dst = _build_open_cmd(dst)
        remote_root = dst.get("remote_path") or "/"

        self._ensure_remote_dir(open_dst, remote_root)

        cmds1 = [
            open_dst,
            f'cd "{remote_root}"',
            f'synchronize remote -mirror -delete "{self.local_files_dir}"',
        ]
        self._winscp_run(cmds1)

        others_remote = remote_root.rstrip("/") + "/Others"
        self._ensure_remote_dir(open_dst, others_remote)

        cmds2 = [
            open_dst,
            f'cd "{others_remote}"',
            f'synchronize remote -mirror -delete "{self.local_others_dir}"',
        ]
        self._winscp_run(cmds2)

    def initial_full_sync(self) -> None:
        with self.lock:
            self.ui_cb("Initial sync: source -> local")
            self._sync_source_to_local()
            self.ui_cb("Initial sync: local -> destination")
            self._sync_local_to_dest()
            self.ui_cb("Initial sync completed")

    def sync_once(self) -> None:
        with self.lock:
            self.ui_cb("Sync: source -> local")
            self._sync_source_to_local()
            self.ui_cb("Sync: local -> destination")
            self._sync_local_to_dest()
            self.ui_cb("Sync completed")

    def loop(self, tick_cb: Callable[[int, int], None]) -> None:
        remaining = self.interval
        while not self.stop_flag.is_set():
            if self.pause_flag.is_set():
                time.sleep(0.2)
                continue

            time.sleep(1)
            remaining = max(0, remaining - 1)
            tick_cb(remaining, self.interval)

            if remaining == 0:
                try:
                    self.sync_once()
                except Exception as e:
                    append_error(self.error_log, "Periodic sync failed", str(e))
                    self.ui_cb("Sync failed (see errors.txt)")
                remaining = self.interval

    def start_loop_thread(self, tick_cb: Callable[[int, int], None]) -> None:
        t = threading.Thread(target=self.loop, args=(tick_cb,), daemon=True)
        t.start()

    def pause(self) -> None:
        self.pause_flag.set()

    def resume(self) -> None:
        self.pause_flag.clear()

    def stop(self) -> None:
        self.stop_flag.set()


class SetupUI(tk.Tk):
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self.configure(bg="#151515")
        self.title(cfg.app.get("name", "PortableTransfer MMR"))
        self.geometry("520x520+140+140")
        self.resizable(False, False)

        def row(label: str, default: str) -> tk.Entry:
            tk.Label(self, text=label, bg="#151515", fg="white", anchor="w").pack(
                fill="x", padx=14, pady=(10, 2)
            )
            e = tk.Entry(self, bg="#1e1e1e", fg="white", insertbackground="white")
            e.pack(fill="x", padx=14)
            e.insert(0, default)
            return e

        s = cfg.source
        u = cfg.upload

        self.e_src_host = row("Source Host", s.get("host", ""))
        self.e_src_port = row("Source Port", str(s.get("port", 993)))
        self.e_src_proto = row("Source Protocol (implicit/explicit)", s.get("protocol", "explicit"))
        self.e_src_path = row("Source Remote Path", s.get("remote_path", "/"))
        self.e_src_folder = row("Local Folder Name", s.get("folder_name", "Files"))

        tk.Label(
            self, text="Source Username (required)", bg="#151515", fg="white", anchor="w"
        ).pack(fill="x", padx=14, pady=(10, 2))
        self.e_src_user = tk.Entry(self, bg="#1e1e1e", fg="white", insertbackground="white")
        self.e_src_user.pack(fill="x", padx=14)
        self.e_src_user.insert(0, s.get("user", ""))

        tk.Label(
            self, text="Source Password (required)", bg="#151515", fg="white", anchor="w"
        ).pack(fill="x", padx=14, pady=(10, 2))
        self.e_src_pass = tk.Entry(
            self, show="*", bg="#1e1e1e", fg="white", insertbackground="white"
        )
        self.e_src_pass.pack(fill="x", padx=14)
        self.e_src_pass.insert(0, s.get("password", ""))

        self.e_dst_host = row("Destination Host", u.get("host", ""))
        self.e_dst_port = row("Destination Port", str(u.get("port", 993)))
        self.e_dst_proto = row(
            "Destination Protocol (implicit/explicit)", u.get("protocol", "explicit")
        )
        self.e_dst_path = row("Destination Remote Path", u.get("remote_path", "/"))

        tk.Label(
            self, text="Destination Username (required)", bg="#151515", fg="white", anchor="w"
        ).pack(fill="x", padx=14, pady=(10, 2))
        self.e_dst_user = tk.Entry(self, bg="#1e1e1e", fg="white", insertbackground="white")
        self.e_dst_user.pack(fill="x", padx=14)
        self.e_dst_user.insert(0, u.get("user", ""))

        tk.Label(
            self, text="Destination Password (required)", bg="#151515", fg="white", anchor="w"
        ).pack(fill="x", padx=14, pady=(10, 2))
        self.e_dst_pass = tk.Entry(
            self, show="*", bg="#1e1e1e", fg="white", insertbackground="white"
        )
        self.e_dst_pass.pack(fill="x", padx=14)
        self.e_dst_pass.insert(0, u.get("password", ""))

        self.e_interval = row(
            "Sync Interval (seconds)", str(cfg.app.get("default_interval_sec", 30))
        )

        tk.Button(self, text="Start", bg="#2a2a2a", fg="white", bd=0, command=self.on_start).pack(
            pady=18
        )

        self.result = None

    def on_start(self) -> None:
        try:
            src_user = self.e_src_user.get().strip()
            src_pass = self.e_src_pass.get().strip()
            dst_user = self.e_dst_user.get().strip()
            dst_pass = self.e_dst_pass.get().strip()

            if not src_user or not src_pass or not dst_user or not dst_pass:
                messagebox.showerror(
                    self.cfg.app.get("name"),
                    "Username and password are required for both Source and Destination.",
                )
                return

            interval = int(self.e_interval.get().strip() or "30")
            if interval <= 0:
                interval = int(self.cfg.app.get("default_interval_sec", 30))

            self.cfg.source.update(
                {
                    "host": self.e_src_host.get().strip() or self.cfg.source.get("host", ""),
                    "port": int(self.e_src_port.get().strip() or self.cfg.source.get("port", 993)),
                    "protocol": (
                        self.e_src_proto.get().strip()
                        or self.cfg.source.get("protocol", "explicit")
                    ).lower(),
                    "remote_path": self.e_src_path.get().strip()
                    or self.cfg.source.get("remote_path", "/"),
                    "folder_name": self.e_src_folder.get().strip()
                    or self.cfg.source.get("folder_name", "Files"),
                    "user": src_user,
                    "password": src_pass,
                }
            )

            self.cfg.upload.update(
                {
                    "host": self.e_dst_host.get().strip() or self.cfg.upload.get("host", ""),
                    "port": int(self.e_dst_port.get().strip() or self.cfg.upload.get("port", 993)),
                    "protocol": (
                        self.e_dst_proto.get().strip()
                        or self.cfg.upload.get("protocol", "explicit")
                    ).lower(),
                    "remote_path": self.e_dst_path.get().strip()
                    or self.cfg.upload.get("remote_path", "/"),
                    "user": dst_user,
                    "password": dst_pass,
                }
            )

            self.result = interval
            self.destroy()
        except Exception as e:
            messagebox.showerror(self.cfg.app.get("name"), str(e))


class FloatingUI(TkinterDnD.Tk if DND_OK else tk.Tk):
    def __init__(self, cfg: AppConfig, engine: SyncEngine, interval: int):
        super().__init__()
        self.cfg = cfg
        self.engine = engine
        self.interval = interval
        self.remaining = interval
        self.paused = False
        self.pinned = True
        self._minimized = False

        self.geometry("420x330+120+120")
        self.configure(bg="#151515")
        self.attributes("-topmost", True)
        self.overrideredirect(True)

        self.bind("<Map>", self._on_map_restore)

        bar = tk.Frame(self, bg="#222", height=38)
        bar.pack(fill="x")

        self.title_lbl = tk.Label(
            bar,
            text=cfg.app.get("name", "PortableTransfer MMR"),
            bg="#222",
            fg="white",
            font=("Segoe UI", 10, "bold"),
        )
        self.title_lbl.pack(side="left", padx=10)

        self.pin_btn = tk.Button(
            bar, text="PIN", bg="#222", fg="white", bd=0, width=4, command=self.toggle_pin
        )
        self.pin_btn.pack(side="right", padx=6)

        tk.Button(bar, text="-", bg="#222", fg="white", bd=0, width=3, command=self.minimize).pack(
            side="right", padx=6
        )
        tk.Button(bar, text="X", bg="#222", fg="white", bd=0, width=3, command=self.close).pack(
            side="right", padx=6
        )

        for w in (bar, self.title_lbl):
            w.bind("<Button-1>", self.start_drag)
            w.bind("<B1-Motion>", self.drag)

        self.timer_label = tk.Label(self, text="", bg="#151515", fg="white", font=("Segoe UI", 10))
        self.timer_label.pack(pady=(12, 2))

        self.status_label = tk.Label(
            self, text="Ready", bg="#151515", fg="#cfcfcf", font=("Segoe UI", 9)
        )
        self.status_label.pack(pady=(0, 8))

        btn_row = tk.Frame(self, bg="#151515")
        btn_row.pack(pady=2)

        self.pause_btn = tk.Button(btn_row, text="Pause", width=12, command=self.toggle_pause)
        self.pause_btn.pack(side="left", padx=6)

        self.sync_btn = tk.Button(btn_row, text="Sync Now", width=12, command=self.sync_now)
        self.sync_btn.pack(side="left", padx=6)

        drop_text = "Drop files/folders here\n(Copy to Others, sync on schedule)"
        self.drop = tk.Label(self, text=drop_text, bg="#1e1e1e", fg="white", relief="ridge")
        self.drop.pack(expand=True, fill="both", padx=12, pady=12)

        if DND_OK:
            self.drop.drop_target_register(DND_FILES)
            self.drop.dnd_bind("<<Drop>>", self.on_drop)

        self.after(200, self._start_initial)

    def _start_initial(self) -> None:
        self.status_label.config(text="Initial sync started...")
        self.pause_btn.config(state="disabled")
        self.sync_btn.config(state="disabled")

        def worker():
            try:
                self.engine.initial_full_sync()
                self.after(0, lambda: self.status_label.config(text="Initial sync completed."))
            except Exception as e:
                append_error(self.engine.error_log, "Initial sync failed", str(e))
                self.after(
                    0, lambda: self.status_label.config(text="Initial sync failed (see errors.txt)")
                )
            finally:
                self.after(0, self._enable_controls_and_start_loop)

        threading.Thread(target=worker, daemon=True).start()

    def _enable_controls_and_start_loop(self) -> None:
        self.pause_btn.config(state="normal")
        self.sync_btn.config(state="normal")
        self.engine.set_interval(self.interval)
        self.engine.ui_cb = lambda s: self.after(0, lambda: self.status_label.config(text=s))
        self.engine.start_loop_thread(self._tick_update)
        self.after(1000, self._ui_tick)

    def _tick_update(self, remaining: int, interval: int) -> None:
        self.remaining = remaining
        self.interval = interval

    def _ui_tick(self) -> None:
        self.timer_label.config(text=f"Next sync in {self.remaining}s / {self.interval}s")
        self.after(1000, self._ui_tick)

    def toggle_pin(self) -> None:
        self.pinned = not self.pinned
        self.attributes("-topmost", self.pinned)
        self.pin_btn.config(text="PIN" if self.pinned else "UNPIN")

    def minimize(self) -> None:
        self._minimized = True
        self.overrideredirect(False)
        self.iconify()

    def _on_map_restore(self, _e) -> None:
        if self._minimized:
            self._minimized = False
            self.after(0, lambda: self.overrideredirect(True))

    def toggle_pause(self) -> None:
        if not self.paused:
            self.paused = True
            self.engine.pause()
            self.pause_btn.config(text="Resume")
            self.status_label.config(text="Paused")
        else:
            self.paused = False
            self.engine.resume()
            self.pause_btn.config(text="Pause")
            self.status_label.config(text="Resumed")

    def sync_now(self) -> None:
        if self.paused:
            return
        self.status_label.config(text="Syncing now...")
        self.remaining = self.interval

        def worker():
            try:
                self.engine.sync_once()
                self.after(0, lambda: self.status_label.config(text="Sync completed."))
            except Exception as e:
                append_error(self.engine.error_log, "Sync Now failed", str(e))
                self.after(0, lambda: self.status_label.config(text="Sync failed (see errors.txt)"))

        threading.Thread(target=worker, daemon=True).start()

    def on_drop(self, e) -> None:
        try:
            items = self.tk.splitlist(e.data)
        except Exception:
            items = [e.data]

        dst_dir = self.engine.local_others_dir
        ensure_dir(dst_dir)

        for p in items:
            p = p.strip()
            if p.startswith("{") and p.endswith("}"):
                p = p[1:-1]

            if not os.path.exists(p):
                continue

            name = os.path.basename(p.rstrip("\\/"))
            target = os.path.join(dst_dir, name)

            try:
                if os.path.isdir(p):
                    if os.path.exists(target):
                        shutil.rmtree(target, ignore_errors=True)
                    shutil.copytree(p, target)
                else:
                    shutil.copy2(p, target)
            except Exception as ex:
                append_error(self.engine.error_log, "Drop copy failed", f"{p}\n{str(ex)}")

        self.status_label.config(text="Copied to Others. Will sync on schedule.")

    def start_drag(self, e) -> None:
        self._dx, self._dy = e.x, e.y

    def drag(self, e) -> None:
        self.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def close(self) -> None:
        try:
            self.engine.stop()
        except Exception:
            pass
        self.destroy()
        os._exit(0)


def main(config_path: str = "config.json") -> None:
    if not os.path.isfile(config_path):
        messagebox.showerror(
            "PortableTransfer MMR", "config.json not found. Copy config.example.json first."
        )
        return

    paths, mmr = load_mmr_transfer(config_path)
    cfg = AppConfig(app=mmr.app, source=mmr.source, upload=mmr.upload)

    if not os.path.isfile(paths.winscp_com):
        messagebox.showerror(
            cfg.app.get("name", "PortableTransfer MMR"), f"WinSCP not found:\n{paths.winscp_com}"
        )
        return

    setup = SetupUI(cfg)
    setup.mainloop()
    if setup.result is None:
        return

    interval = int(setup.result)
    engine = SyncEngine(paths, cfg)
    engine.set_interval(interval)

    ui = FloatingUI(cfg, engine, interval)
    ui.mainloop()


if __name__ == "__main__":
    main()
