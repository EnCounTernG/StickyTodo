from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts" / "portable_data.ps1"


class PortableBuildTests(unittest.TestCase):
    def test_existing_portable_data_survives_rebuild(self) -> None:
        self.assertTrue(HELPER.exists(), "portable data preservation helper is missing")

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            portable = root / "portable"
            backup = root / "backup"
            examples = root / "examples"
            (portable / "data").mkdir(parents=True)
            examples.mkdir()

            old_memos = [{"id": "old", "project": "legacy", "text": "keep me"}]
            (portable / "data" / "memos.json").write_text(
                json.dumps(old_memos), encoding="utf-8"
            )
            (portable / "config.json").write_text('{"opacity": 0.7}', encoding="utf-8")
            (examples / "memos.example.json").write_text("[]", encoding="utf-8")
            (examples / "weekly_reports.example.json").write_text("[]", encoding="utf-8")

            self._run_helper("Backup", portable, backup, examples)

            for path in sorted(portable.rglob("*"), reverse=True):
                if path.is_file():
                    path.unlink()
                elif path.is_dir():
                    path.rmdir()
            portable.rmdir()

            self._run_helper("Restore", portable, backup, examples)

            restored = json.loads(
                (portable / "data" / "memos.json").read_text(encoding="utf-8")
            )
            self.assertEqual(old_memos, restored)
            self.assertEqual(
                '{"opacity": 0.7}',
                (portable / "config.json").read_text(encoding="utf-8"),
            )
            self.assertEqual(
                [],
                json.loads(
                    (portable / "data" / "weekly_reports.json").read_text(
                        encoding="utf-8"
                    )
                ),
            )

        build_script = (ROOT / "build.ps1").read_text(encoding="utf-8")
        self.assertIn("portable_data.ps1", build_script)
        self.assertIn("-Action Backup", build_script)
        self.assertIn("-Action Restore", build_script)

    def _run_helper(
        self,
        action: str,
        portable: Path,
        backup: Path,
        examples: Path,
    ) -> None:
        completed = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(HELPER),
                "-Action",
                action,
                "-PortableRoot",
                str(portable),
                "-BackupRoot",
                str(backup),
                "-ExamplesRoot",
                str(examples),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(0, completed.returncode, completed.stderr or completed.stdout)


if __name__ == "__main__":
    unittest.main()
