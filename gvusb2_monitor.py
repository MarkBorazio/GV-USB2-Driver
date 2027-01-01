"""Passive diagnostics. Never request buffers or change the live OBS source."""
import os
from pathlib import Path
import platform
import re
import statistics
import time

VERSION = "v0.4.0-rc.1"
DURATION = 300
ERRORS = ("iso_errors", "urb_errors", "counter_gaps", "short_packets", "no_buffer", "overflows")


def timing_path(device):
    folder = (Path("/sys/class/video4linux") / Path(device).name / "device").resolve()
    for parent in (folder, *folder.parents):
        if (parent / "gvusb2_timing").is_file():
            return parent
    raise RuntimeError("Live diagnostics need the updated driver. Install it and restart.")


def cpu():
    with open("/proc/stat") as stream:
        ticks = list(map(int, stream.readline().split()[1:9]))
    return sum(ticks), ticks[3] + ticks[4]


def obs_processes():
    found = []
    for name in Path("/proc").glob("[0-9]*/comm"):
        try:
            if name.read_text().strip() == "obs" and name.stat().st_uid == os.getuid():
                found.append(name.with_name("stat"))
        except OSError:
            continue
    return found


def obs_cpu(paths):
    if not paths:
        return None
    try:
        # Fields 14 and 15 follow the process name in parentheses.
        return sum(sum(map(int, p.read_text().rsplit(")", 1)[1].split()[11:13]))
                   for p in paths) / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError):
        return None


def obs_log():
    home = Path.home()
    roots = [Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config"),
             home / ".var/app/com.obsproject.Studio/config"]
    paths = [p for root in roots for p in (root / "obs-studio/logs").glob("*.txt")
             if p.is_file() and not p.is_symlink()]
    return max(paths, key=lambda p: p.stat().st_mtime, default=None)


def numeric_obs(log, offset=0):
    """Only return fixed keys and numbers. Never copy log lines or filenames."""
    if log is None:
        return {}
    try:
        with log.open("rb") as stream:
            end = stream.seek(0, 2)
            stream.seek(max(offset, end - 2_000_000))
            text = stream.read().decode(errors="replace")
    except OSError:
        return {}
    result = {}
    patterns = {
        "output_fps": r"\bfps:\s*(\d+/\d+)",
        "output_frames": r"Total frames output:\s*(\d+)",
        "render_lag_frames": r"lagged frames due to rendering lag/stalls:\s*(\d+)",
        "encoding_lag_frames": r"skipped frames due to encoding lag:\s*(\d+)",
    }
    for key, pattern in patterns.items():
        matches = re.findall(pattern, text, re.I)
        if matches:
            result[key] = matches[-1]
    return result


def parse_snapshot(folder):
    lines = (folder / "gvusb2_timing").read_text().splitlines()
    stream, active, count = map(int, lines[0].split())
    if not active:
        raise RuntimeError("No active video. Keep the GV-USB2 source visible in OBS.")
    rows = [tuple(map(int, line.split())) for line in lines[1:]]
    stats = {k: int(v) for k, v in (x.split("=") for x in
             (folder / "gvusb2_stats").read_text().split())}
    return stream, count, rows, stats


def describe(values):
    if not values:
        return "unavailable"
    v = sorted(values)
    return (f"mean {statistics.mean(v):.3f}, median {statistics.median(v):.3f}, "
            f"p95 {v[int(.95*(len(v)-1))]:.3f}, max {v[-1]:.3f}")


class Monitor:
    def __init__(self, device, setting):
        self.folder = timing_path(device)
        self.setting = setting
        self.processes = obs_processes()
        try:
            self.log = obs_log() if self.processes else None
            self.offset = self.log.stat().st_size if self.log else 0
        except OSError:
            self.log, self.offset = None, 0
        self.fps = numeric_obs(self.log).get("output_fps", "unavailable")
        self.stream, self.count, _, self.initial = parse_snapshot(self.folder)
        self.last = self.initial
        self.wall = time.strftime("%Y-%m-%d %H:%M:%S %z")
        self.start = self.previous = time.monotonic()
        self.prev_cpu = cpu()
        self.prev_obs = obs_cpu(self.processes)
        self.frames, self.samples, self.markers = [], [], []
        self.lost = 0
        self.stalls = []
        self.stall_start = None
        self.elapsed = 0

    def sample(self):
        stream, total, rows, stats = parse_snapshot(self.folder)
        if stream != self.stream or total < self.count:
            raise RuntimeError("The capture stream restarted.")
        now = time.monotonic()
        self.elapsed = now - self.start
        new = total - self.count
        if not new and now - self.previous >= 0.2 and self.stall_start is None:
            self.stall_start = self.previous - self.start
        if new and self.stall_start is not None:
            self.stalls.append((self.previous-self.start, (self.previous-self.start-self.stall_start)*1000))
            self.stall_start = None
        self.lost += max(0, new - len(rows))
        first = max(self.count, total - len(rows))
        for index, (ns, usb, completions) in enumerate(rows[len(rows)-(total-first):], first):
            t = ns / 1e9 - self.start
            if t >= 0:
                self.frames.append((index, t, usb / 1000, completions))
        self.count = total
        current, obs = cpu(), obs_cpu(self.processes)
        ticks = current[0] - self.prev_cpu[0]
        busy = 100 * (1 - (current[1]-self.prev_cpu[1])/ticks) if ticks > 0 else None
        usage = None
        if obs is not None and self.prev_obs is not None and obs >= self.prev_obs and now > self.previous:
            usage = 100 * (obs - self.prev_obs) / (now - self.previous)
        self.samples.append((self.elapsed, busy, usage, new,
                             *(stats[k] - self.last[k] for k in ERRORS)))
        self.prev_cpu, self.prev_obs, self.previous, self.last = current, obs, now, stats

    def report(self, reason):
        obs = numeric_obs(self.log, self.offset)
        fps = obs.pop("output_fps", self.fps)
        intervals = [(b[1], (b[1]-a[1])*1000) for a, b in zip(self.frames, self.frames[1:])
                     if b[0] == a[0]+1]
        values = [ms for _, ms in intervals]
        median = statistics.median(values) if values else 0
        gaps = [(t, ms) for t, ms in intervals if ms > 1.5*median]
        usb = [(t, ms) for _, t, ms, _ in self.frames if ms > 4]
        rate = "unavailable"
        if len(self.frames) > 1:
            a, b = self.frames[0], self.frames[-1]
            if b[1] > a[1]:
                rate = f"{(b[0]-a[0])/(b[1]-a[1]):.5f}"
        delta = " ".join(f"{k}={self.last[k]-self.initial[k]}" for k in ("fields","odd_fields",*ERRORS))
        rows = [
            f"GV-USB2 live {VERSION} | {platform.release()} | {self.wall} | {self.elapsed:.2f}s | {reason}",
            f"Output FPS override x100000 (0=default): {self.setting} | OBS output FPS from log: {fps}",
            "OBS log counters written since start (last output session, may include setup): " +
            (" ".join(f"{k}={v}" for k,v in obs.items()) or "unavailable"),
            f"Input (0 composite, 1 S-Video): {self.initial['input']} | packets/transfer: {self.initial['packets_per_urb']}",
            f"Driver FPS: {rate} | frame samples: {len(self.frames)} | unread timing samples: {self.lost}",
            "Counter changes: " + delta,
            "Frame intervals ms: " + describe(values),
            "Largest USB callback interval per frame ms: " + describe([x[2] for x in self.frames]),
            "System busy % (all CPUs): " + describe([x[1] for x in self.samples if x[1] is not None]),
            "OBS CPU % (100 = one core): " + describe([x[2] for x in self.samples if x[2] is not None]),
            f"Frame gaps >1.5x median: {len(gaps)} | frames with USB gaps >4 ms: {len(usb)}",
            "Timing flags indicate possible stalls, not proof of visible stutter. Unread samples are monitor overruns.",
            "Times in seconds since start. CPU samples cover the previous interval. Blank means unavailable.",
            "event,end_s,duration_ms",
        ]
        events = [(t, "frame_gap", ms) for t, ms in gaps] + [(t, "usb_gap", ms) for t, ms in usb]
        events += [(t, "no_frames_poll", ms) for t, ms in self.stalls]
        if self.stall_start is not None:
            events.append((self.elapsed, "no_frames_poll", (self.elapsed-self.stall_start)*1000))
        events += [(t, "user_mark", 0) for t in self.markers]
        rows += [f"{name},{t:.6f},{ms:.3f}" for t, name, ms in sorted(events)]
        rows.append("end_s,system_busy_pct,obs_cpu_pct,frames," + ",".join(ERRORS))
        rows.extend(",".join("" if x is None else f"{x:.3f}" if isinstance(x, float) else str(x)
                             for x in sample) for sample in self.samples)
        rows.append("frame,driver_s,max_usb_gap_ms,usb_completions")
        rows.extend(f"{n},{t:.6f},{ms:.3f},{num}" for n,t,ms,num in self.frames)
        return "\n".join(rows) + "\n"
