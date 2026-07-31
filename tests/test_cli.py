import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from floating_memo.cli import main


class CliTests(unittest.TestCase):
    def test_add_list_and_resolve(self):
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(io.StringIO()) as output:
            root = Path(temp)
            self.assertEqual(main(["--data-root", str(root), "add", "--project", "Work", "--text", "Ship it"]), 0)
            added = json.loads(output.getvalue())
            memo_id = added["id"]
            output.seek(0); output.truncate(0)
            self.assertEqual(main(["--data-root", str(root), "resolve", "--id", memo_id]), 0)
            output.seek(0); output.truncate(0)
            self.assertEqual(main(["--data-root", str(root), "list"]), 0)
            self.assertTrue(json.loads(output.getvalue())[0]["resolved"])
