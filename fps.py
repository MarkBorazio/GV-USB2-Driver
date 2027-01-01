"""GV-USB2 reported frame rate control for Linux."""
import glob
import subprocess
import tkinter as tk
from tkinter import ttk
from decimal import Decimal, InvalidOperation

CONTROL = "reported_fps_x100000"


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


def main():
    root = tk.Tk()
    root.title("GV-USB2 • Frame rate")
    box = ttk.Frame(root, padding=22)
    box.pack(fill="both", expand=True)
    box.columnconfigure(0, weight=1)
    status = tk.StringVar()
    device = ttk.Combobox(box, state="readonly")
    device.grid(row=0, column=0, sticky="ew")
    ttk.Label(box, text="Reported FPS", font=("Sans", 16, "bold")).grid(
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
                        ("60", "60"), ("29.97", "29.97003"), ("25", "25")]:
        ttk.Button(presets, text=label, command=lambda r=rate: select(r)).pack(side="left")

    def update(request=None):
        path = device.get()
        if not path:
            status.set("No compatible card found. Load the patched driver and refresh.")
            return
        try:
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

    def apply():
        try:
            update(units(value.get()))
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
    ttk.Button(box, text="Refresh", command=refresh).grid(row=0, column=1)
    ttk.Button(box, text="Restore default", command=lambda: update(0)).grid(
        row=4, column=0, sticky="w")
    ttk.Button(box, text="Apply FPS", command=apply).grid(row=4, column=1)
    ttk.Label(box, textvariable=status, wraplength=440).grid(
        row=5, columnspan=2, pady=(16, 4), sticky="w")
    ttk.Label(box, text="Changes the rate apps see. The console controls frame arrival.").grid(
        row=6, columnspan=2, sticky="w")
    refresh()
    root.mainloop()


if __name__ == "__main__":
    main()
