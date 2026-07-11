"""Unit tests for ChromaMatch core logic."""

import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import Chromamatch as cm


class StyleProfileTests(unittest.TestCase):
    def test_scale_style_profile_full_strength(self):
        profile = cm.STYLE_PROFILES["sargent"]
        scaled = cm.scale_style_profile(profile, 1.0)
        self.assertEqual(scaled["value_bands"], profile["value_bands"])

    def test_scale_style_profile_zero_returns_none(self):
        profile = cm.STYLE_PROFILES["sargent"]
        self.assertIsNone(cm.scale_style_profile(profile, 0.0))

    def test_scale_style_profile_scales_temperature_push(self):
        profile = dict(cm.STYLE_PROFILES["titian"])
        scaled = cm.scale_style_profile(profile, 0.5)
        self.assertAlmostEqual(scaled["temperature_push"], profile["temperature_push"] * 0.5)

    def test_resolve_style_list_all(self):
        slugs = cm.resolve_style_list("all")
        self.assertIn("titian", slugs)
        self.assertEqual(len(slugs), len(cm.STYLE_PROFILES))

    def test_resolve_style_list_none(self):
        self.assertEqual(cm.resolve_style_list("none"), [])

    def test_load_style_profiles_custom(self):
        backup = dict(cm.STYLE_PROFILES)
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
                json.dump({
                    "custom-test": {
                        "display_name": "Custom Test",
                        "value_bands": 3,
                        "merge_value_threshold": 9.0,
                        "edge_keep_percentile": 50.0,
                    }
                }, fh)
                path = fh.name
            cm.load_style_profiles(path)
            self.assertIn("custom-test", cm.STYLE_PROFILES)
            self.assertEqual(cm.STYLE_PROFILES["custom-test"]["value_bands"], 3)
        finally:
            cm.STYLE_PROFILES.clear()
            cm.STYLE_PROFILES.update(backup)
            cm.refresh_style_choices()
            if "path" in locals():
                os.remove(path)

    def test_temperature_push_warms_lab(self):
        lab = np.array([[50.0, 0.0, 0.0]], dtype=np.float32)
        warmed = cm._temperature_push_lab(lab, 0.35)
        self.assertGreater(warmed[0, 2], lab[0, 2])


class TilingTests(unittest.TestCase):
    def test_canvas_needs_tiling_large_canvas(self):
        needs, pw, ph = cm._canvas_needs_tiling(24, 30, "letter", 0.5)
        self.assertTrue(needs)
        self.assertGreater(pw, 0)

    def test_canvas_needs_tiling_small_canvas(self):
        needs, _, _ = cm._canvas_needs_tiling(6, 6, "letter", 0.5)
        self.assertFalse(needs)

    def test_tile_crop_rects_cover_canvas(self):
        pw, ph = cm._printable_size_in("letter", 0.5)
        rects = cm._tile_crop_rects(24, 30, pw, ph, 0.25)
        self.assertGreater(len(rects), 1)
        max_x1 = max(r[6] for r in rects)
        max_y1 = max(r[7] for r in rects)
        self.assertAlmostEqual(max_x1, 24.0)
        self.assertGreaterEqual(max_y1, 29.0)


class RecipeTests(unittest.TestCase):
    def test_delta_e_identical_zero(self):
        lab = [50.0, 10.0, -20.0]
        self.assertAlmostEqual(cm.delta_e_2000(lab, lab), 0.0, places=3)

    def test_match_quality_labels(self):
        self.assertEqual(cm.match_quality(1.5)[0], "excellent")
        self.assertEqual(cm.match_quality(5.0)[0], "fair")
        self.assertEqual(cm.match_quality(9.0)[0], "poor")

    def test_paint_database_requires_both_k_and_s(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump({
                "Test Paint": {"lab": [50, 0, 0], "weight": 1.0, "K": [1, 1, 1]}
            }, fh)
            path = fh.name
        try:
            with self.assertRaises(ValueError):
                cm.load_paint_database(path)
        finally:
            os.remove(path)


class StyleMergeTests(unittest.TestCase):
    def test_apply_style_merges_adjacent_regions(self):
        labels = np.array([
            [0, 0, 1, 1],
            [0, 0, 1, 1],
            [2, 2, 2, 2],
            [2, 2, 2, 2],
        ], dtype=np.uint8)
        palette_lab = np.array([
            [30.0, 5.0, 5.0],
            [32.0, 5.0, 5.0],
            [80.0, 2.0, 10.0],
        ], dtype=np.float32)
        profile = {
            "value_bands": 2,
            "merge_value_threshold": 20.0,
            "merge_all_same_band": True,
            "edge_keep_percentile": 70.0,
        }
        merged = cm.apply_style_to_labels(labels, palette_lab, profile)
        self.assertLess(len(np.unique(merged)), len(np.unique(labels)))


if __name__ == "__main__":
    unittest.main()
