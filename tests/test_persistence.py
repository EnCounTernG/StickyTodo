import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from floating_memo.persistence import atomic_write_json, restore_files, snapshot_files


class PersistenceTests(unittest.TestCase):
    def test_atomic_write_replaces_complete_json(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data.json"
            atomic_write_json(path, {"old": True})
            atomic_write_json(path, {"new": True})

            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"new": True})
            self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_snapshot_restore_recovers_existing_and_missing_files(self):
        with tempfile.TemporaryDirectory() as temp:
            existing = Path(temp) / "existing.json"
            missing = Path(temp) / "missing.json"
            existing.write_bytes(b"before")
            snapshot = snapshot_files([existing, missing])
            existing.write_bytes(b"after")
            missing.write_bytes(b"created")

            restore_files(snapshot)

            self.assertEqual(existing.read_bytes(), b"before")
            self.assertFalse(missing.exists())

    def test_failed_replace_keeps_original_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data.json"
            path.write_text('{"safe": true}', encoding="utf-8")

            with patch("floating_memo.persistence.os.replace", side_effect=OSError("disk")):
                with self.assertRaises(OSError):
                    atomic_write_json(path, {"unsafe": True})

            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"safe": True})
