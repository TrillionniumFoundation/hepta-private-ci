import unittest

import numpy as np

from student.fit import fit
from .blocks import (Assembly, NODES, SOURCES, SIZE, count, empty, pack, shard, solve_heads,
                     stats, unpack)


class StatisticsTests(unittest.TestCase):
    def setUp(self):
        self.groups = []
        self.messages = []
        for source in SOURCES:
            for i in range(NODES):
                records = [(f"{i:08x}", j, (int(source == "gpt"),) + (0,) * 63, i)
                           for j in range(i % 3 + 1)]
                self.groups.extend(records)
                self.messages.append(shard(source, i, records))
        self.manifest = dict(slots=[m for m, _ in self.messages])
        self.a = Assembly(self.manifest)

    def deliver(self):
        for meta, body in reversed(self.messages):
            self.assertTrue(self.a.ingest(meta["slot"], self.a.pin, meta, body))
            self.assertFalse(self.a.ingest(meta["slot"], self.a.pin, meta, body))

    def test_additivity_replay_and_post_withdrawal(self):
        self.deliver()
        merged = self.a.aggregate()
        self.assertEqual(count(merged), len(self.groups))
        np.testing.assert_array_equal(merged, stats(self.groups))
        self.assertEqual(solve_heads(merged), fit(self.groups, True))
        self.a.withdraw("claude")
        self.assertEqual(solve_heads(self.a.aggregate()), fit([r for r in self.groups if r[2][0]], True))
        m, b = self.messages[-1]
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            self.a.ingest(m["slot"], self.a.pin, m, b)
        self.a.withdraw("gpt")
        with self.assertRaisesRegex(ValueError, "missing"):
            self.a.aggregate()

    def test_missing_misrouted_relabelled_modified_or_stale(self):
        m, b = self.messages[0]
        for args in ((1, self.a.pin, m, b), (0, self.a.pin, dict(m, records="changed"), b),
                     (0, self.a.pin, m, b[:-1]), (0, "obsolete", m, b)):
            with self.assertRaisesRegex(ValueError, "slot identity"):
                self.a.ingest(*args)
        with self.assertRaisesRegex(ValueError, "missing"):
            self.a.aggregate()

    def test_bad_blocks(self):
        block = empty()
        self.assertEqual(len(pack(block)), SIZE)
        with self.assertRaisesRegex(ValueError, "block size"):
            unpack(pack(block)[1:])
        block[0, 0] = 65536
        with self.assertRaisesRegex(ValueError, "block range"):
            pack(block)
        block[0, 0] = 1
        with self.assertRaisesRegex(ValueError, "nonbinary"):
            pack(block)
