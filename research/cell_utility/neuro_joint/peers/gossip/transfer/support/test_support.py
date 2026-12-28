import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..compact.fields import D, N, SLOTS
from ..policy import Inputs, Panel, fit
from ..projection.study import forecast
from .study import run
from .protocol import (DEFAULT, DEFAULT_DOWN, DEFAULT_UP, DRAWS, FAULTS, KEEP, OMIT,
                       SCHEDULE, SUPPORT, State, contribution, decode, defaults,
                       eligible, encode, merge, replay, support, synthetic, without_self)


def fake_panel(slots):
    raw = []
    for slot in slots:
        key = [0] * 64
        for j, bit in enumerate((5, 4, 3, 2, 11, 0)):
            key[bit] = (slot >> j) & 1
        raw.append(bytes(key))
    x = Inputs(tuple(raw), np.array(slots), np.zeros(len(raw), dtype=int), 1)
    return Panel(x, np.arange(len(raw)) % 2)


class SupportTests(TestCase):
    def test_fit_default_and_later_outside_slots(self):
        self.assertEqual(int(KEEP.sum()), 16)
        examples = fake_panel(SLOTS[KEEP])
        local = fit(examples)
        self.assertEqual(support(examples.inputs.bins), SUPPORT)
        self.assertTrue(eligible(local.prior[SLOTS], SUPPORT))
        np.testing.assert_array_equal(local.prior[SLOTS[OMIT]], np.full(16, DEFAULT))
        self.assertEqual(DEFAULT_UP, 128)
        self.assertEqual(DEFAULT_DOWN, 257)
        # Future lookups outside the transmitted set remain well-defined.
        new = fake_panel(SLOTS[OMIT])
        estimates = forecast(local, new.inputs, local.prior[SLOTS][None, :])
        np.testing.assert_array_equal(estimates, np.full((16, 1), DEFAULT))
        joint = fit(examples, new)
        self.assertFalse(eligible(joint.prior[SLOTS], support(SLOTS)))

    def test_prior_and_witness_are_both_necessary(self):
        p = np.full(D, DEFAULT)
        self.assertTrue(eligible(p, SUPPORT))
        self.assertFalse(eligible(p, None))
        self.assertFalse(eligible(p, (1 << D) - 1))
        for i in np.flatnonzero(OMIT):
            q = p.copy()
            q[i] += 1 / 65535
            self.assertFalse(eligible(q, SUPPORT))
        for invalid in (0, -1, 1 << D, True, 2.5):
            with self.assertRaises(ValueError):
                eligible(p, invalid)
        with self.assertRaises(ValueError):
            support(np.array([-1]))
        with self.assertRaises(ValueError):
            support(np.array([4]))

    def test_fallback_survives_cancellation(self):
        low, high = np.full(D, DEFAULT), np.full(D, DEFAULT)
        index = np.flatnonzero(OMIT)[0]
        low[index], high[index] = 127/255, 129/255
        value = merge(contribution(low, SUPPORT, 1), contribution(high, SUPPORT, 1))
        self.assertTrue(value.wide)
        self.assertTrue((value.values[:, OMIT] == defaults(value.counts, False)).all())

    def test_every_frame_and_future_slot_equal_with_full_width(self):
        labels = np.arange(N)
        for tag in FAULTS:
            local, masks = zip(*(synthetic(i, tag) for i in range(N)), strict=True)
            p = np.stack([x[0] for x in local])
            small, bill = replay(p, masks, labels, 0)
            wide, other = replay(p, masks, labels, 0, force=True)
            self.assertEqual(small.wide, tag != "default")
            self.assertEqual(bill["wide_down"], N-1 if tag != "default" else 0)
            if tag == "default":
                self.assertLess(bill["total"], 14850)
            else:
                self.assertGreater(bill["total"], 14850)
            self.assertLessEqual(bill["total"], other["total"])
            np.testing.assert_array_equal(small.values, wide.values)
            for i in range(N):
                own = contribution(p[i], masks[i], labels[i])
                left, right = without_self(own, small), without_self(own, wide)
                for u, v in zip(left, right, strict=True):
                    np.testing.assert_array_equal(u, v)

    def test_cannot_relabel_or_truncate_frame(self):
        token = b"session1"
        small = contribution(np.full(D, DEFAULT), SUPPORT, 1)
        raw = encode(token, 0, N-1, False, small)
        for invalid in (b"W9" + raw[2:], raw[:-1], raw+b"x"):
            with self.assertRaises(ValueError):
                decode(token, 0, N-1, False, invalid)
        with self.assertRaises(ValueError):
            decode(token, 1, N-1, False, raw)
        fake = State(small.counts, np.zeros_like(small.values), False)
        with self.assertRaises(ValueError):
            encode(token, 0, N-1, False, fake)

    def test_acknowledging_narrow_when_local_member_was_wide_fails(self):
        local = contribution(np.full(D, DEFAULT), None, 0)
        root = State(local.counts, local.values, False)
        with self.assertRaises(ValueError):
            without_self(local, root)


class ArchiveTests(TestCase):
    def test_costs_include_fallback(self):
        published = json.loads(Path(__file__).with_name("results.json").read_bytes())
        bill = published["charges"]
        self.assertEqual(published["pipe"]["frames"], 2*(N-1)*len(SCHEDULE))
        self.assertEqual(published["pipe"]["bytes"], len(DRAWS)*bill["conditional"]["total"] +
                         sum(row["total"] for row in bill["synthetic"].values()))
        self.assertLess(published["pipe"]["max_difference"], 1e-12)
        self.assertEqual(bill["synthetic"]["missing"], bill["wide"])

    @skipUnless(os.environ.get("MINI_TREE"), "public pinned Git clone required")
    def test_rebuild(self):
        expected = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(run(os.environ["MINI_TREE"]), expected)
