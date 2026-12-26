from fractions import Fraction
import json
import os
import unittest

import numpy as np

from unknown_api import HERE, Prompt, Task, clusters, grouped, load, split
from unknown_features import Blocks, block
from unknown_fit import best, fit
from unknown_native import packet
from unknown_score import gates


def example(q, a, b):
    return Prompt(q, ((a, "tool "+a, "first"), (b, "tool "+b, "other")))


class Unknown(unittest.TestCase):
    def test_transitive_closure(self):
        q = [example("first", "A", "B"), example("Second?", "B", "C"),
             example("second", "X", "Y"), example("whole", "E", "F")]
        self.assertEqual(clusters(q), [0, 0, 0, 3])
        links = [q[0], Prompt("other", (("G", "tool A", ""), ("K", "tool K", "")))]
        self.assertEqual(clusters(links), [0, 0])

    def test_blocks_ignore_other_fields_and_order(self):
        q = example("Add two and list all green things", "math.add", "paint.green")
        s = Prompt(q.question, tuple((x, "a different service", "") for x, _, _ in q.options))
        np.testing.assert_equal(block(s, "N"), block(q, "N"))
        for kind in ("N", "D", "P"):
            np.testing.assert_equal(block(Prompt(q.question, q.options[::-1]), kind), block(q, kind)[::-1])

    def test_equal_group_weight(self):
        q = example("book", "a", "b")
        rows = [Task(i, i//3, 0, q, (1,)) for i in range(4)]
        self.assertEqual(grouped(rows, [1, 1, 1, 0]), Fraction(1, 2))
        c = Blocks()
        self.assertEqual(best([], c, fit(rows, c))["selected"], "N")

    def test_bounds(self):
        a = np.zeros((4, 32), dtype=np.int64)
        b = np.zeros(32, dtype=np.int64)
        self.assertEqual(len(packet(a, b, False, 0, [0]*4)), 520)
        self.assertRaises(ValueError, packet, a, b, False, 0, [0, 1, 4, 0])
        self.assertRaises(ValueError, packet, a+65, b, False, 0, [0]*4)
        self.assertRaises(ValueError, packet, a, b+2**30, False, 0, [0]*4)

    def test_accounting(self):
        s = json.loads((HERE/"unknown_score.json").read_bytes())
        h = json.loads((HERE/"unknown_native.json").read_bytes())
        self.assertEqual(gates(s["reports"]), s["gates"])
        for tag in ("gate", "swap"):
            self.assertEqual(h[tag]["calls"], s["reports"]["all"][tag]["reads"])
            self.assertEqual(h[tag]["cases"], 400)
            self.assertEqual(h[tag]["input_bytes"], 520*h[tag]["calls"])

    @unittest.skipUnless(os.environ.get("APISET"), "pinned task files")
    def test_split(self):
        data = load(os.environ["APISET"])
        covered = []
        for fold in range(5):
            train, cal, test = split(data, fold)
            self.assertFalse({r.group for r in train+cal} & {r.group for r in test})
            covered.extend(r.number for r in test)
        self.assertEqual(sorted(covered), list(range(400)))
