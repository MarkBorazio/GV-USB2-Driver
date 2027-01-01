"""Simulate five minutes with one 67 ms interval, one USB delay and a user mark."""
import tempfile
from pathlib import Path
from unittest.mock import patch
import gvusb2_monitor as m

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    log = root / "log"
    log.write_text("fps: 60000/1001\nOutput 'old': Total frames output: 111\n")
    timing = root / "gvusb2_timing"
    stats = root / "gvusb2_stats"
    def snapshot(count, stream=1, active=1):
        rows = [f"{stream} {active} {count}"]
        for n in range(max(0,count-64),count):
            t = 10**9 + round((n+1)*10**9/30) + (33333333 if n == 900 else 0)
            rows.append(f"{t} {10000 if n==900 else 2000} 16")
        timing.write_text("\n".join(rows))
        stats.write_text("input=1 packets_per_urb=16 odd_fields=0 fields=%d " % (2*count) +
                         " ".join(f"{k}={int(k=='iso_errors' and count>900)}" for k in m.ERRORS))
    snapshot(0)
    with patch.object(m,'timing_path',return_value=root), patch.object(m,'obs_log',return_value=log), \
         patch.object(m,'obs_processes',return_value=[1]), patch.object(m,'cpu') as cpu, \
         patch.object(m,'obs_cpu') as obs, patch.object(m.time,'monotonic') as now:
        now.return_value = 1
        cpu.return_value = (100,50)
        obs.return_value = 0
        session = m.Monitor('/dev/video0',5982611)
        for i in range(1,601):
            snapshot(i*15)
            now.return_value = 1+i/2
            cpu.return_value = (100+i*100,50+i*75)
            obs.return_value = i/4
            session.sample()
        session.markers.append(30.1)
        with log.open('a') as f:
            f.write("Output 'private': Number of lagged frames due to rendering lag/stalls: 12 (0.1%)\n")
            f.write("Video stopped, number of skipped frames due to encoding lag: 3/18000\n")
        report = session.report("complete")
        for fragment in ["Driver FPS: 30.00000", "frame samples: 9000", "iso_errors=1",
                         "Frame gaps >1.5x median: 1", "user_mark,30.100000", "usb_gap,30.",
                         "OBS CPU % (100 = one core): mean 50.000", "mean 25.000",
                         "60000/1001", "render_lag_frames=12", "encoding_lag_frames=3"]:
            assert fragment in report, fragment
        assert "private" not in report and "output_frames=" not in report
        snapshot(9100)
        session.sample()
        assert session.lost == 36
        for stream,active in [(1,0),(2,1)]:
            snapshot(9100,stream,active)
            try:
                session.sample()
            except RuntimeError:
                continue
            raise AssertionError("Missed stream interruption")
print("Live monitor tests passed")
