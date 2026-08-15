# -*- coding: utf-8 -*-
"""Unit tests for the SmoothGuard core. Pure stdlib.

Run from the repo root:
    python -m unittest discover -s tests -v
"""
import math
import unittest

from deadband import DeadbandGate, soft_position, adaptive_band


class TestDeadbandGate(unittest.TestCase):
    def test_holds_inside_zone(self):
        g = DeadbandGate(band=0.02)
        # signals inside +-band must never change the state
        for s in (0.0, 0.01, -0.01, 0.02, -0.02):
            self.assertEqual(g.update(s), 0)

    def test_flips_only_outside_band(self):
        g = DeadbandGate(band=0.02)
        self.assertEqual(g.update(0.02), 0)      # exactly on the edge -> hold
        self.assertEqual(g.update(0.0201), 1)    # just past +band -> long
        self.assertEqual(g.update(-0.02), 1)     # on the edge -> hold
        self.assertEqual(g.update(-0.0201), 0)   # just past -band -> flat

    def test_hysteresis_no_whipsaw(self):
        # a signal oscillating within the zone must produce zero flips
        g = DeadbandGate(band=0.05)
        g.update(0.10)                           # enter long
        for s in (0.01, -0.03, 0.02, -0.04, 0.0):
            g.update(s)
        self.assertEqual(g.state, 1)
        self.assertEqual(g.stats["flips"], 1)    # only the entry

    def test_band_zero_is_hard_threshold(self):
        g = DeadbandGate(band=0.0)
        self.assertEqual(g.update(1e-9), 1)      # any positive -> long
        self.assertEqual(g.update(-1e-9), 0)     # any negative -> flat

    def test_start_state_respected(self):
        g = DeadbandGate(band=0.02, start=1)
        self.assertEqual(g.state, 1)
        self.assertEqual(g.update(0.0), 1)       # inside zone, stays long

    def test_negative_band_raises(self):
        with self.assertRaises(ValueError):
            DeadbandGate(band=-0.01)

    def test_reset_keeps_stats(self):
        g = DeadbandGate(band=0.02)
        g.update(0.05); g.update(-0.05)          # 2 flips
        g.reset(0)
        self.assertEqual(g.state, 0)
        self.assertEqual(g.stats["flips"], 2)    # stats survive reset

    def test_stats_shape(self):
        g = DeadbandGate(band=0.02)
        for s in (0.05, 0.01, -0.05, 0.0):
            g.update(s)
        st = g.stats
        self.assertEqual(st["updates"], 4)
        self.assertEqual(st["flips"], 2)
        self.assertTrue(0.0 <= st["in_zone_fraction"] <= 1.0)


class TestSoftPosition(unittest.TestCase):
    def test_midpoint(self):
        self.assertAlmostEqual(soft_position(0.0, 0.03), 0.5)

    def test_bounds_and_monotonic(self):
        prev = -1.0
        for s in (-1.0, -0.1, 0.0, 0.1, 1.0):
            p = soft_position(s, 0.1)
            self.assertTrue(0.0 < p < 1.0)
            self.assertGreater(p, prev)          # strictly increasing
            prev = p

    def test_symmetry(self):
        self.assertAlmostEqual(soft_position(0.2, 0.05) + soft_position(-0.2, 0.05), 1.0)

    def test_bad_temperature_raises(self):
        for t in (0.0, -1.0):
            with self.assertRaises(ValueError):
                soft_position(0.1, t)


class TestAdaptiveBand(unittest.TestCase):
    def test_too_few_samples(self):
        self.assertEqual(adaptive_band([]), 0.0)
        self.assertEqual(adaptive_band([0.5]), 0.0)

    def test_scales_with_noise(self):
        quiet = adaptive_band([0.0, 0.01, -0.01, 0.0], k=1.0)
        loud = adaptive_band([0.0, 0.5, -0.5, 0.0], k=1.0)
        self.assertGreater(loud, quiet)

    def test_matches_k_times_std(self):
        xs = [1.0, 2.0, 3.0, 4.0]
        mean = sum(xs) / len(xs)
        std = math.sqrt(sum((x - mean) ** 2 for x in xs) / (len(xs) - 1))
        self.assertAlmostEqual(adaptive_band(xs, k=0.6), 0.6 * std)


if __name__ == "__main__":
    unittest.main()
