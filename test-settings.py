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
