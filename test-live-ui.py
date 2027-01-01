"""Run the installed desktop app under Xvfb with an accelerated live source."""
import runpy
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk

app = runpy.run_path("/usr/local/bin/gvusb2-fps")["main"]
env = app.__globals__
monitor = env["monitor"]
monitor.DURATION = 1
root = tk.Tk()
errors = []


def find_button(widget, label):
    if isinstance(widget, ttk.Button) and label in widget["text"]:
        return widget
    for child in widget.winfo_children():
        match = find_button(child, label)
        if match is not None:
            return match


def start():
    find_button(root, "with OBS").invoke()
    find_button(root, "Mark stutter").invoke()


def info(title, message, **kwargs):
    if title == "Report saved":
        root.after_idle(root.destroy)


with tempfile.TemporaryDirectory() as folder:
    path = Path(folder)
    (path / "gvusb2_timing").write_text("1 1 0\n")
    (path / "gvusb2_stats").write_text("fields=0 odd_fields=0 input=1 packets_per_urb=16 " +
                                       " ".join(k+"=0" for k in monitor.ERRORS))
    root.report_callback_exception = lambda *args: errors.append(args)
    root.after(100, start)
    root.after(5000, root.destroy)
    with patch.object(tk, "Tk", return_value=root), patch.object(Path, "home", return_value=path), \
         patch.object(env["glob"], "glob", return_value=["/dev/video0"]), \
         patch.dict(env, read=lambda device: 0), patch.object(monitor, "timing_path", return_value=path), \
         patch.object(env["messagebox"], "askokcancel", return_value=True), \
         patch.object(env["messagebox"], "showinfo", side_effect=info):
        app()
    assert not errors, errors
    reports = list(path.glob("GV-USB2-live-*"))
    assert len(reports) == 1
    assert "user_mark" in reports[0].read_text()
print("Live GUI passed")
