import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from subprocess import CompletedProcess
import fps

save = runpy.run_path("save-fps")["save"]
with TemporaryDirectory() as directory:
    config = Path(directory) / "options"
    param = Path(directory) / "param"
    param.write_text("0")
    save.__globals__.update(CONFIG=config, PARAM=param)
    for value in ["1", "59.82611", "60", "120"]:
        raw = str(fps.units(value))
        save(raw)
        assert config.read_text() == f"options gvusb2_video default_fps={raw}\n"
        assert param.read_text() == raw
    for bad in ["-1", "99999", "12000001", "0\n", "60;true", "1.2"]:
        try:
            save(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    with patch("os.replace", side_effect=OSError("read only")):
        try:
            save("5982611")
        except OSError:
            assert param.read_text() == "12000000"
        else:
            raise AssertionError("write should fail")
    with patch.object(fps, "PARAM", param), patch.object(fps, "HELPER", "save-fps"), \
            patch("subprocess.run", return_value=CompletedProcess([], 0)) as call:
        fps.persist(5982611)
        assert call.call_args.args[0] == ["pkexec", "save-fps", "5982611"]
    save("0")
    save("0")
    assert not config.exists() and param.read_text() == "0"
print("Settings tests passed")

data = """720x480 UYVY interlaced, reported capture FPS 0.500000
0,0,100,0,-1,-1
1,33333,34100,0,1,0
3,100000,101000,1,-1,-1
4,133333,134000,0,-1,-1
"""
report = fps.summarize(data, "iso_errors=2")
for item in ["iso_errors=2", "Driver: 22.50006 FPS", "Missing sequence numbers: 1",
             "Exact consecutive repeats: 1", "Flagged or short buffers: 1",
             "max 66.667", ">1.5x median 1", "reported capture FPS 0.500000"]:
    assert item in report, item
assert "Too few" in fps.summarize("720x480", "none")
print("Diagnostic report tests passed")

import sys
if len(sys.argv) == 2:
    report = fps.summarize(Path(sys.argv[1]).read_text(), "iso_errors=0")
    for item in ["Captured buffers: 900", "Driver: 30.00000 FPS",
                 "Missing sequence numbers: 1", "Exact consecutive repeats: 1",
                 "Flagged or short buffers: 1", "reported capture FPS 0.500000"]:
        assert item in report, item
    print("V4L2 replay passed")
