import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

CONFIG = Path(__file__).resolve().parents[1] / "omarchy-power-config"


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
