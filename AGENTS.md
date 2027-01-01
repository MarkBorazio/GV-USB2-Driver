# Working on the GV-USB2 Linux driver

## Start here

The goal is smooth NTSC Nintendo 64 capture on CachyOS with OBS **Yadif 2x enabled**. The same console and card reportedly look smooth on Windows at 59.94 FPS. Use that as the comparison. Keep the current audio driver, input cable and field order unchanged unless testing one of them deliberately.

**First task:** For intermittent hitches with OBS open, use [the five-minute live test](README.md#test-while-playing-in-obs-v040-rc1). Analyse an existing live report first. Do not start the exclusive 30-second test while OBS is using the device.

The rc.2 hardware test measured 29.91298 captured FPS, 1793 fields, zero USB errors and no long intervals in 30 seconds. Motion was present. A remaining hitch was reported roughly every 30 seconds in OBS. Correlate user marks, frame gaps, USB callback gaps and CPU samples. OBS log counters are aggregate only. The live monitor in gvusb2_monitor.py leaves buffer ownership with OBS. Run `python3 -B test-monitor.py` for the simulated five-minute test.

Read [README.md](README.md) for installation and rollback. Use a checkout of the fork's current `master`. Check `git status -sb`, `git log -1 --oneline` and `git remote -v`. In a fresh clone, remote names may differ. The working fork is `MarkBorazio/GV-USB2-Driver`. The original project is `Isaac-Lozano/GV-USB2-Driver`.

## What the measurements showed

- The v0.3.0-rc.1 report came from kernel `7.4.0-6-cachyos`. Assume active NTSC gameplay and a visible picture in OBS immediately before the diagnostic. The diagnostic opens the card separately after OBS closes.
- In 30 seconds, the driver reported 29.913055 interlaced FPS but delivered 749 buffers at **25.00327 FPS**. It counted 1,500 field markers, including 749 odd markers. USB errors, counter gaps, buffer shortages, overflows, missing sequence numbers and flagged buffers were all zero.
- All 748 comparisons had very little picture change. Analogue noise can make a stationary picture differ byte for byte. Confirm that the diagnostic sees moving gameplay on the correct input. A 50 Hz marker rate alone cannot identify the console's video standard.
- Of 748 frame intervals, 561 rounded to 32 ms and 187 to 64 ms. Every fourth interval was long. Simulating 40 ms frames processed in 32 ms batches reproduced those counts. This explains a possible source of timestamp jitter. It does **not** explain why the average was 25 FPS.
- The separate Messenger clip was 59.94 FPS with periodic holds roughly 0.75 seconds apart. It may have been transcoded. Don't equate those holds with the diagnostic's 160 ms cycle. Prefer an original OBS recording for comparison.

## Run the separate 30-second hardware test with OBS closed

1. Check the running kernel and devices. Use the actual GV-USB2 node from the list. If none is present, report what is missing. Don't guess a device number.

   ```sh
   uname -r
   dkms status
   modinfo -n gvusb2_video
   v4l2-ctl --list-devices
   ```

2. Note the existing OBS profile settings. For a Windows comparison use NTSC-M, the connected Composite or S-Video input, 720×480 UYVY interlaced, Yadif 2x and OBS output 60000/1001. Keep the same settings across runs. The driver's **59.94** preset is suitable. Use **Apply FPS** for temporary tests. Avoid overwriting the user's saved default.
3. Confirm the picture moves in OBS, then close OBS fully before direct capture. Don't interrupt a live recording. Leave the console playing a repeatable moving scene or demo. The diagnostic uses the card's current settings. It doesn't choose an input or launch the game.
4. Run **GV-USB2 FPS → Run diagnostics (30 seconds)** or use the command below from the repo root on Linux. Pass the device path as the last argument. The terminal version needs the installed capture helper and a checkout matching the installed app. It writes a private text report in the user's home directory without saving pictures or sound.

```sh
python3 -B - /dev/video0 <<'PY'
import subprocess, sys, tempfile
from pathlib import Path
import fps

device = sys.argv[1]
subprocess.run(["v4l2-ctl", "-d", device, "--get-input", "--get-standard",
                "--get-fmt-video", "--get-parm"], check=True)
fps.read(device)  # Check that this device exposes the fork's FPS control.
capture = subprocess.run([fps.CAPTURE, device], check=True, text=True,
                         stdout=subprocess.PIPE, timeout=40)
report = fps.summarize(capture.stdout, fps.counters(device))
with tempfile.NamedTemporaryFile(mode="w", dir=Path.home(), delete=False,
                                 prefix="GV-USB2-report-", suffix=".txt") as f:
    f.write(report)
print(f.name)
print(report.split("sequence,driver_us", 1)[0])
PY
```

5. Check for `packets_per_urb=16` in the rc.2 report. This is a better check of what ran than the filename on disk. The report header comes from Python. If the counters are unavailable, verify the loaded module and restart after an upgrade. Keep reports local unless the user asks to share them.

## Decide what to test next

| Observation | Next check |
| --- | --- |
| Still near 25 FPS or almost no motion | Inspect input, status1, sdt and inform. Compare the live picture using the same V4L2 node outside OBS. Verify signal lock before changing frame pacing. |
| Near 30 FPS with moving pictures | Compare median, p95, maximum and count above 1.5× median against rc.1. Look for recurring gaps in the CSV, then test the same scene in OBS. |
| Driver timestamps are regular but application times jump | Inspect dequeue delays and system load. Compare application_us minus driver_us per frame. |
| USB errors, packet counter gaps or buffer shortages | Check the kernel log for this device and USB topology. Change one variable per run. |
| Direct capture looks good but OBS stutters | Check OBS rendering/encoding lag, buffering and field order individually. Compare original recordings with the Windows reference. |

The TW9910 register snapshot is taken just before decoder shutdown. Values are decimal. Negative values indicate read errors. See [TW9910 datasheet](https://datasheet4u.com/pdf/643939/TW9910.pdf) registers 0x01, 0x02 and 0x1C. Distinguish the requested standard from the detected signal. Sequence numbers count submitted buffers only. Repeated pictures and long intervals alone do not prove frame loss.

For each run record the commit, kernel, loaded driver evidence, input, scene, settings, actual capture FPS, timing distribution, motion and error counts. Compare like with like. Report what improved, what regressed and what remains unknown. Don't claim a fix based on compilation or nominal FPS alone.

## Code and tests

- `gvusb2-v4l2.c` handles formats, stream start/stop, input routing and the FPS control. In interlaced mode, V4L2 reports half the slider value. The slider changes metadata only. It does not throttle delivery, modify timestamps or set OBS output.
- `gvusb2-vid.c` assembles fields, timestamps completed buffers and exposes USB counters. `gvusb2-vid.h` sets video transfer sizes. rc.2 uses 16 packets × 8 transfers instead of 256 × 4, nominally 2 ms versus 32 ms per high-speed transfer. Keep audio settings separate.
- `capture.c` collects the raw timing rows. `fps.py` summarises them and reads the counters. `save-fps` manages the system-wide default. `install.sh` and `dkms.conf` control upgrades.
- Run these checks from the repo root. On Linux the replay simulates 900 frames with an intentional gap, repeat and bad buffer. It should measure 30 FPS despite a reported 0.5 FPS.

```sh
sh test-fields.sh
python3 -B test-settings.py
bash -n install.sh
git diff --check
```

```sh
(
  set -eu
  tmp=$(mktemp -d)
  trap 'rm -f "$tmp/replay" "$tmp/frames.csv"; rmdir "$tmp"' EXIT
  cc -Wall -Wextra -Werror -O2 test-capture.c -o "$tmp/replay"
  "$tmp/replay" /dev/null > "$tmp/frames.csv"
  python3 -B test-settings.py "$tmp/frames.csv"
)
```

Use normal user permissions for diagnostics. For driver changes, keep a known working module and rollback plan. Check the DKMS version before installing edited sources because an already-built version can be reused. Uninstalling with `--remove` clears the saved default. Record it first.

When a release is requested, keep the DKMS version, installer upgrade path, report label, README, release notes and workflow checks in sync. Inspect `.github/workflows/` before pushing. A version tag triggers public publication. Verify the published ZIP against the tested commit.
