import tempfile
import unittest
from pathlib import Path

from floating_memo.store import MemoStore


class MemoStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = MemoStore(Path(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def test_add_requires_project_and_text(self):
        with self.assertRaises(ValueError):
            self.store.add("", "text")
        with self.assertRaises(ValueError):
            self.store.add("Project", "   ")

    def test_unresolved_memos_sort_before_resolved_by_project_and_time(self):
        resolved = self.store.add("Alpha", "done first")
        self.store.set_resolved(resolved.id, True)
        open_beta = self.store.add("Beta", "open second")
        open_alpha = self.store.add("Alpha", "open third")

        ordered = self.store.ordered()

        self.assertEqual([memo.id for memo in ordered], [open_alpha.id, open_beta.id, resolved.id])
        self.assertIsNotNone(ordered[-1].resolved_at)

    def test_config_has_theme_and_opacity_defaults_and_persists(self):
        config = self.store.load_config()
        self.assertEqual(config.theme, "奶油纸")
        self.assertEqual(config.opacity, 0.82)
        config.background = "#112233"
        self.store.save_config(config)
        self.assertEqual(self.store.load_config().background, "#112233")

    def test_config_has_layout_defaults_and_persists(self):
        config = self.store.load_config()
        self.assertEqual(
            (config.memo_spacing, config.overlay_width, config.overlay_min_height),
            (0, 380, 160),
        )

        config.memo_spacing = 9
        config.overlay_width = 520
        config.overlay_min_height = 310
        self.store.save_config(config)

        loaded = self.store.load_config()
        self.assertEqual(
            (loaded.memo_spacing, loaded.overlay_width, loaded.overlay_min_height),
            (9, 520, 310),
        )

    def test_config_clamps_invalid_layout_values_on_load(self):
        self.store.config_path.write_text(
            '{"memo_spacing": -1, "overlay_width": 5000, "overlay_min_height": 20}',
            encoding="utf-8",
        )

        loaded = self.store.load_config()

        self.assertEqual(
            (loaded.memo_spacing, loaded.overlay_width, loaded.overlay_min_height),
            (0, 800, 160),
        )

    def test_deleting_last_memo_preserves_its_project(self):
        memo = self.store.add("长期项目", "唯一条目")

        self.store.delete(memo.id)

        self.assertIn("长期项目", self.store.projects())

    def test_priority_is_created_and_can_be_updated(self):
        memo = self.store.add("项目", "重要事项", priority="high")
        self.assertEqual(memo.priority, "high")

        updated = self.store.update(memo.id, "项目", "普通事项", priority="low")

        self.assertEqual(updated.priority, "low")
        self.assertEqual(self.store.get(memo.id).priority, "low")

    def test_invalid_priority_is_rejected(self):
        with self.assertRaises(ValueError):
            self.store.add("项目", "事项", priority="urgent")
