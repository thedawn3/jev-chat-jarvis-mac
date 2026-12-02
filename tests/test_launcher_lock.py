import subprocess
import tempfile
import unittest
from pathlib import Path


class LauncherLockTests(unittest.TestCase):
    def test_changed_lock_syncs_existing_venv_and_retries_on_failure(self):
        build = (Path(__file__).resolve().parents[1] / "packaging" / "build_app.sh").read_text()
        block = build.split('export HF_HUB_DISABLE_TELEMETRY=1\n', 1)[1]
        block = block.split('\nlog "启动 hud.py"', 1)[0].replace("@PYTHON_PIN@", "3.12")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            venv = root / "venv"
            (venv / "bin").mkdir(parents=True)
            interpreter = venv / "bin" / "python"
            interpreter.write_text("#!/bin/sh\necho 3.12\n")
            interpreter.chmod(0o755)
            bundle = root / "res" / "app"
            bundle.mkdir(parents=True)
            lock = bundle / "uv.lock"
            lock.write_text("lock v1\n")
            log = root / "log"
            calls = root / "sync"

            def launch(fail=False):
                script = """
set -u
VENV="$1" RES="$2" LOG="$3" CALLS="$4" FAIL="$5"
log() { :; }
osascript() { :; }
die() { exit 1; }
uv() {
    [ "$1 $2" = "sync --frozen" ] || return 2
    echo sync >> "$CALLS"
    [ "$FAIL" = 0 ]
}
"""
                return subprocess.run(
                    ["bash", "-c", script + block, "launcher", str(venv),
                     str(bundle.parent), str(log), str(calls), str(int(fail))],
                    capture_output=True,
                ).returncode

            self.assertEqual(launch(), 0)
            self.assertEqual(calls.read_text().splitlines(), ["sync"])
            self.assertEqual(launch(), 0)
            self.assertEqual(calls.read_text().splitlines(), ["sync"])
            lock.write_text("lock v2\n")
            self.assertEqual(launch(fail=True), 1)
            self.assertEqual(launch(), 0)
            self.assertEqual(launch(), 0)
            self.assertEqual(calls.read_text().splitlines(), ["sync"] * 3)
            self.assertTrue(interpreter.exists())
