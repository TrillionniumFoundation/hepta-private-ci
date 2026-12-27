"""Lossless SDK check, ambiguity and independent pair coverage checks."""
import asyncio
from hashlib import sha256
from importlib.util import find_spec
from itertools import combinations,permutations
import json
from pathlib import Path
import unittest

import order_graph as g
import order_receipt as r

PUBLISHED = json.loads(Path(__file__).with_name("order_receipt.json").read_text())


class TestRecords(unittest.TestCase):
    def test_receipt(self):
        rows = [r.decode(i,q) for i,q in enumerate(PUBLISHED["records"])]
        self.assertEqual(PUBLISHED["raw"],sha256("".join(map(r.dump,rows)).encode()).hexdigest())
        summary = r.summarize(rows)
        self.assertEqual(summary,PUBLISHED["summary"])
        self.assertEqual(summary["totals"]["active"],[1095,0,0,3504])
        self.assertEqual(summary["totals"]["first"],summary["totals"]["repeat"])
        self.assertEqual(summary["reverse_pass"],1)
        rows[0]["received"][0] ^= 1
        with self.assertRaises(ValueError):
            r.summarize(rows)

    def test_compatibility(self):
        worlds = list(g.relations())
        self.assertEqual(len(set(worlds)),219)
        for w,row in zip(worlds,PUBLISHED["records"]):
            for mask in row[:3]:
                witnessed = [edge for i,edge in enumerate(g.ARCS) if mask&(1<<i)]
                compatible = [u for u in worlds if all(p[::-1] not in u for p in witnessed)]
                self.assertIn(w,compatible)
                self.assertEqual(frozenset.union(*compatible),g.possible(witnessed))

    def test_context_and_missing(self):
        self.assertIsNone(g.sort((0,1),g.possible([])))
        for w in g.relations():
            flipped = {(b,a) for a,b in w}
            valid = [q for q in permutations(g.ALL) if g.respects(q,w|flipped)]
            self.assertEqual(bool(valid),not bool(w))

    @unittest.skipUnless(find_spec("agents") and find_spec("openai"),"optional SDK integration")
    def test_replay(self):
        import sdk_order as s
        s.offline_only()
        for i,w in enumerate(g.relations()):
            if i in (0,29,107,218):
                self.assertEqual(r.decode(i,PUBLISHED["records"][i]),asyncio.run(s.one(i,w)))


if __name__=="__main__":
    unittest.main()
