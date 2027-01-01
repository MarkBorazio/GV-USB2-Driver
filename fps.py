#!/usr/bin/python3 -I
"""GV-USB2 reported frame rate control for Linux."""
from pathlib import Path
import glob
import platform
import statistics
import tempfile
import time
from tkinter import messagebox
import subprocess
import tkinter as tk
from tkinter import ttk
from decimal import Decimal, InvalidOperation

CONTROL = "output_fps_x100000"


def units(value):
    fps = Decimal(value)
    if not fps.is_finite() or not 1 <= fps <= 120 or fps.as_tuple().exponent < -5:
        raise ValueError
    return int(fps * 100000)


def ctl(device, *args):
    result = subprocess.run(["v4l2-ctl", "-d", device, *args],
                            capture_output=True, text=True, timeout=3)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Device unavailable")
    return result.stdout


def read(device):
    return int(ctl(device, "--get-ctrl", CONTROL).split(":")[-1].strip())


PARAM = Path("/sys/module/gvusb2_video/parameters/default_fps")
HELPER = "/usr/local/libexec/gvusb2-save-fps"


def persist(rate):
    if not Path(HELPER).is_file() or not PARAM.exists():
        raise RuntimeError("Install the new DKMS driver and restart before saving defaults.")
    result = subprocess.run(["pkexec", HELPER, str(rate)], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Save cancelled. Default unchanged.")


CAPTURE = "/usr/local/libexec/gvusb2-capture"


def summarize(data, stats):
    lines = data.splitlines()
    if not lines:
        raise ValueError("No capture data")
    rows = [line.split(",") for line in lines[1:]]
    report = ["GV-USB2 diagnostics v0.3.0-rc.1 | 30 s | " + platform.release(), lines[0],
              "Driver counters: " + stats.strip(), f"Captured buffers: {len(rows)}"]
    if len(rows) >= 2:
        for col, name in [(1, "Driver"), (2, "Application")]:
            times = [int(row[col]) / 1000 for row in rows]
            intervals = sorted(b - a for a, b in zip(times, times[1:]))
            mid = statistics.median(intervals)
            span = times[-1] - times[0]
            fps = 1000 * len(intervals) / span if span > 0 else 0
            report.append(f"{name}: {fps:.5f} FPS between first and last frame, "
                          f"intervals (ms) min {min(intervals):.3f}, median {mid:.3f}, "
                          f"p95 {intervals[int(.95 * (len(intervals)-1))]:.3f}, "
                          f"max {max(intervals):.3f}, >1.5x median {sum(x > 1.5*mid for x in intervals)}")
        seq = [int(row[0]) for row in rows]
        gaps = sum(max(0, b-a-1) for a, b in zip(seq, seq[1:]))
        report.extend([f"Missing sequence numbers: {gaps}",
                       f"Flagged or short buffers: {sum(int(r[3]) for r in rows)}",
                       f"Exact consecutive repeats: {sum(r[4] == '1' for r in rows)}",
                       f"Low motion pairs (mean luma change < 2): {sum(0 <= float(r[5]) < 2 for r in rows)}"])
    else:
        report.append("Too few frames to measure timing. Check the console and video input.")
    report.extend(["Sequence numbers count submitted buffers only. Long intervals and repeats",
                   "can occur without dropped frames. Low motion includes still scenes.",
                   "Field counters count status packets. Counter gaps count mismatches, not lost frames.",
                   "Times are microseconds since stream start. -1 means no valid comparison.",
                   "sequence,driver_us,application_us,buffer_error,exact_repeat,mean_luma_change"])
    return "\n".join(report + lines[1:]) + "\n"


def counters(device):
    folder = (Path("/sys/class/video4linux") / Path(device).name / "device").resolve()
    for parent in (folder, *folder.parents):
        try:
            return (parent / "gvusb2_stats").read_text()
        except OSError:
            continue
    return "unavailable (check driver version and restart)"


def main():
    root = tk.Tk()
    root.title("GV-USB2 • Frame rate")
    box = ttk.Frame(root, padding=22)
    box.pack(fill="both", expand=True)
    box.columnconfigure(0, weight=1)
    status = tk.StringVar()
    device = ttk.Combobox(box, state="readonly")
    device.grid(row=0, column=0, sticky="ew")
    ttk.Label(box, text="Output FPS", font=("Sans", 16, "bold")).grid(
        row=1, column=0, sticky="w", pady=(22, 8))
    value = tk.StringVar(value="59.82611")
    entry = ttk.Spinbox(box, from_=1, to=120, increment=.00001, format="%.5f",
                        textvariable=value, width=12)
    entry.grid(row=1, column=1, pady=(22, 8))
    position = tk.DoubleVar(value=59.82611)
    slider = ttk.Scale(box, from_=1, to=120, variable=position, length=400,
                       command=lambda x: value.set(f"{float(x):.5f}"))
    slider.grid(row=2, columnspan=2, sticky="ew")
    presets = ttk.Frame(box)
    presets.grid(row=3, columnspan=2, pady=12)

    def select(rate):
        position.set(float(rate))
        value.set(rate)

    for label, rate in [("N64 240p", "59.82611"), ("59.94", "59.94006"),
                        ("60", "60"), ("50", "50")]:
        ttk.Button(presets, text=label, command=lambda r=rate: select(r)).pack(side="left")

    saved = tk.StringVar()

    def show_default():
        try:
            rate = int(PARAM.read_text())
            label = f"{rate / 100000:.5f}" if rate else "TV standard"
            saved.set(f"Default for all GV-USB2 cards: {label}")
        except (OSError, ValueError):
            saved.set("Saving requires the new driver and a restart.")

    def update(request=None, remember=False):
        show_default()
        path = device.get()
        if not path:
            status.set("No compatible card found. Load the patched driver and refresh.")
            return
        try:
            if remember:
                persist(request)
                show_default()
            if request is not None:
                ctl(path, "--set-ctrl", f"{CONTROL}={request}")
            current = read(path)
            if request is not None and current != request:
                raise RuntimeError("The card did not retain the requested FPS.")
            label = "Driver default"
            if current:
                label = f"{current / 100000:.5f}"
                select(label)
            status.set(f"Active • {label}   |   Reopen your capture source after changes.")
        except (OSError, subprocess.TimeoutExpired, RuntimeError, ValueError) as error:
            status.set(str(error))

    def apply(remember=False):
        try:
            update(units(value.get()), remember)
        except (ValueError, InvalidOperation):
            status.set("Enter 1–120 FPS with up to five decimal places.")

    def refresh():
        paths = []
        for path in sorted(glob.glob("/dev/video[0-9]*")):
            try:
                read(path)
                paths.append(path)
            except FileNotFoundError:
                status.set("Install v4l-utils to use this control.")
                return
            except (OSError, subprocess.TimeoutExpired, RuntimeError, ValueError):
                continue
        device["values"] = paths
        device.set(device.get() if device.get() in paths else next(iter(paths), ""))
        update()

    device.bind("<<ComboboxSelected>>", lambda event: update())
    entry.bind("<Return>", lambda event: apply())
    refresh_button = ttk.Button(box, text="Refresh", command=refresh)
    refresh_button.grid(row=0, column=1)
    actions = ttk.Frame(box)
    actions.grid(row=4, columnspan=2)
    ttk.Button(actions, text="Apply FPS", command=apply).pack(side="left")
    ttk.Button(actions, text="Save as default", command=lambda: apply(True)).pack(side="left")
    ttk.Button(actions, text="Restore defaults", command=lambda: update(0, True)).pack(side="left")
    ttk.Label(box, textvariable=saved).grid(row=7, columnspan=2, sticky="w")
    ttk.Label(box, textvariable=status, wraplength=440).grid(
        row=5, columnspan=2, pady=(16, 4), sticky="w")
    ttk.Label(box, text="Interlaced capture reports half this rate for OBS Yadif 2x.").grid(
        row=6, columnspan=2, sticky="w")
    def diagnose():
        path = device.get()
        if not path:
            status.set("Select a GV-USB2 first.")
            return
        if not messagebox.askokcancel("Run diagnostics",
                "Close OBS and turn on the console. Keep the game moving for 30 seconds. "
                "Only numbers are saved. No video or audio is recorded."):
            return
        try:
            data = tempfile.TemporaryFile(mode="w+")
            proc = subprocess.Popen([CAPTURE, path], stdout=data, stderr=subprocess.PIPE, text=True)
        except OSError as error:
            status.set(str(error))
            return
        start = time.monotonic()
        widgets = [device, refresh_button, run, *actions.winfo_children()]
        for widget in widgets:
            widget.state(["disabled"])
        entry.unbind("<Return>")

        def cancel():
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            data.close()
            root.destroy()

        root.protocol("WM_DELETE_WINDOW", cancel)

        def tick():
            elapsed = time.monotonic() - start
            if proc.poll() is None and elapsed < 38:
                status.set(f"Keep playing… {max(0, 30-int(elapsed))} seconds left")
                root.after(250, tick)
                return
            try:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                    raise RuntimeError("Capture timed out. Check the console and USB connection.")
                if proc.returncode:
                    raise RuntimeError("Close OBS and check the card. " + proc.stderr.read().strip())
                data.seek(0)
                report = summarize(data.read(), counters(path))
                with tempfile.NamedTemporaryFile(mode="w", dir=Path.home(),
                        prefix="GV-USB2-report-", suffix=".txt", delete=False) as output:
                    output.write(report)
                status.set(f"Report saved to {output.name}")
                messagebox.showinfo("Diagnostics complete", f"Share this file from your home folder:\n{output.name}")
            except (OSError, RuntimeError, ValueError) as error:
                status.set(str(error))
            finally:
                data.close()
                proc.stderr.close()
                for widget in widgets:
                    widget.state(["!disabled"])
                entry.bind("<Return>", lambda event: apply())
                root.protocol("WM_DELETE_WINDOW", root.destroy)

        tick()

    run = ttk.Button(box, text="Run diagnostics (30 seconds)", command=diagnose)
    run.grid(row=8, columnspan=2, pady=(14, 0))
    refresh()
    root.mainloop()


if __name__ == "__main__":
    main()
