import json
import os
from pathlib import Path
import pty
import runpy
import select
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "omarchy-power-config"


class ConfigTest(unittest.TestCase):
    def test_atomic_apply_follows_symlink_and_reloads_shell(self):
        apply_changes = runpy.run_path(str(CONFIG))["apply_changes"]
        with tempfile.TemporaryDirectory() as work:
            tmp = Path(work)
            target = tmp / "target.json"
            target.write_text("{}")
            target.chmod(0o640)
            old_inode = target.stat().st_ino
            link = tmp / "shell.json"
            link.symlink_to(target)
            with patch.dict(apply_changes.__globals__, {"shell_json_path": lambda: str(link)}):
                with patch.dict(apply_changes.__globals__, {"run_step": unittest.mock.Mock()}) as g:
                    with patch("shutil.which", return_value="/mock/omarchy"):
                        apply_changes({}, {"idle": {"lock": 600}}, False)
                    g["run_step"].assert_called_once_with(["omarchy", "restart", "shell"])
            self.assertTrue(link.is_symlink())
            self.assertNotEqual(target.stat().st_ino, old_inode)
            self.assertEqual(target.stat().st_mode & 0o777, 0o640)
            self.assertEqual(json.loads(target.read_text()), {"idle": {"lock": 600}})

    def test_write_error_keeps_pending_edits(self):
        app = runpy.run_path(str(CONFIG))["App"]
        ui = unittest.mock.Mock()
        ui.dirty.return_value = True
        ui.saved = "previous"
        with patch.dict(app.do_apply.__globals__, {
            "suspend_tui": unittest.mock.Mock(),
            "resume_tui": unittest.mock.Mock(),
            "apply_changes": unittest.mock.Mock(side_effect=OSError("disk full")),
        }):
            app.do_apply(ui)
        self.assertEqual(ui.saved, "previous")
        self.assertIn("disk full", ui.show_status.call_args.args[0])
        ui.stdscr.getch.assert_not_called()

    def test_tui_runs_on_terminals_with_few_capabilities(self):
        for term in ("linux", "vt100", "xterm-256color"):
            with self.subTest(term=term), tempfile.TemporaryDirectory() as home:
                config = Path(home) / ".config/omarchy"
                config.mkdir(parents=True)
                (config / "shell.json").write_text("{}")
                pid, fd = pty.fork()
                if pid == 0:
                    os.environ.update(TERM=term, HOME=home, LINES="40", COLUMNS="100")
                    # As root the TUI looks for the home of SUDO_USER.
                    code = ("import os, runpy, sys; os.geteuid = lambda: 1000; "
                            "runpy.run_path(sys.argv[1], run_name='__main__')")
                    os.execv(sys.executable, [sys.executable, "-c", code, str(CONFIG)])
                output = b""
                # Edit a timeout (opens the number input), then quit and confirm.
                keys = [b"j", b"j", b"\n", b"5", b"\n", b"q", b"y"]
                while True:
                    try:
                        ready, _, _ = select.select([fd], [], [], 0.5)
                        if ready:
                            output += os.read(fd, 65536)
                        elif keys:
                            os.write(fd, keys.pop(0))
                        else:
                            break
                    except OSError:  # the program exited
                        break
                _, status = os.waitpid(pid, 0)
                os.close(fd)
                self.assertEqual(os.waitstatus_to_exitcode(status), 0, output[-800:])
                self.assertEqual(keys, [], "exited before every key was sent")

    def test_upgrade_keeps_edited_lid_settings(self):
        with tempfile.TemporaryDirectory() as work:
            tmp = Path(work)
            source = (ROOT / "install.sh").read_text()
            for line, replacement in (
                ('LOGIND_DROPIN="/etc/systemd/logind.conf.d/20-omarchy-power.conf"', f'LOGIND_DROPIN="{tmp}/lid.conf"'),
                ('TUI_BIN="/usr/local/bin/omarchy-power-config"', f'TUI_BIN="{tmp}/tui"'),
                ('REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"', f'REPO_DIR="{ROOT}"'),
                ("if [[ $EUID -eq 0 ]]; then", "if false; then"),
                ("\n  remove_legacy\n\n  step \"Installing", "\n  step \"Installing"),
            ):
                self.assertEqual(source.count(line), 1, line)
                source = source.replace(line, replacement)
            script = tmp / "install.sh"
            script.write_text(source)
            (tmp / "bin").mkdir()
            for name, body in (("sudo", '[ "$1" = -v ] || "$@"'), ("systemctl", ":"), ("omarchy", ":")):
                command = tmp / "bin" / name
                command.write_text(f"#!/bin/sh\n{body}\n")
                command.chmod(0o755)
            config = tmp / ".config/omarchy"
            config.mkdir(parents=True)
            (config / "shell.json").write_text("{}")
            env = dict(os.environ, HOME=work, PATH=f"{tmp}/bin:{os.environ['PATH']}")

            subprocess.run(["bash", script], env=env, check=True, capture_output=True)
            stock = (ROOT / "logind/20-omarchy-power.conf").read_text()
            self.assertEqual((tmp / "lid.conf").read_text(), stock)
            edited = stock.replace("HandleLidSwitch=suspend", "HandleLidSwitch=hibernate")
            (tmp / "lid.conf").write_text(edited)
            subprocess.run(["bash", script], env=env, check=True, capture_output=True)
            self.assertEqual((tmp / "lid.conf").read_text(), edited)
