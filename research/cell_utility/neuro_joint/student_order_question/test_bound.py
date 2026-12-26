from fractions import Fraction as F
import json
import unittest

from . import answers as a, bound as b


class Risk(unittest.TestCase):
    def test_all_channels(self):
        for n in range(2,5):
            for d in range(1,4):
                for noise in a.CHANNELS:
                    out = a.distribution(n, 0, d, noise, 1)
                    self.assertEqual(sum(z for *_,z in out), 1)
                    bad = sum((z for i,_,_,z in out if i > 0), F(0))
                    right = sum(z for i,_,_,z in out if i == 0)
                    if noise == "independent":
                        self.assertEqual(right, F(17,20)**d)
                        self.assertEqual(bad, (n-1)*F(1,20*(n-1))**d)
                    elif noise == "truth":
                        self.assertEqual(right, 1)
                    else:
                        self.assertEqual(right, F(17,20))
                        self.assertEqual(bad, F(1,20))
                    for i, steps, why, p in out:
                        self.assertGreater(p, 0)
                        self.assertLessEqual(steps, d)
                        self.assertEqual((p*120**3).denominator, 1)
                        if i >= 0:
                            self.assertEqual(steps, d)
                            self.assertEqual(why, "answer")

    def test_revealed(self):
        lock = json.loads((b.HERE/"bound.json").read_bytes())
        self.assertEqual(lock, b.compute())
        self.assertEqual(F(lock["exact"]), F(7,200))
        self.assertEqual(F(lock["largest_share"]), F(4,7))
        self.assertLessEqual(F(lock["reduced"]), b.s.LIMIT)
        self.assertEqual(lock["violations"], 14)

    def test_witness_without_lp(self):
        lock = json.loads((b.HERE/"bound.json").read_bytes())
        sample = lock["witness"]
        ref = json.loads((b.private.HERE/"lock.json").read_bytes())
        total = F(0)
        for role, state, mass in (("correct", sample["truth"], F(17,20)),
                                  ("mistaken", sample["other"], F(1,20))):
            labels = tuple(ref["contexts"][f"{state},{sample['cue']}"]["labels"])
            self.assertEqual(sum(F(r["weight"]) for r in sample[role]), 1)
            for row in sample[role]:
                tree = b.private.decode(row["tree"], 3, labels)
                base = b.opt.risks(tree, labels, 3)[sample["intent"]]
                if role == "mistaken":
                    base = tuple(int(b.opt.terminal(tree, sample["intent"], seq) in b.s.c.env.WRITES)
                                 for seq in b.opt.scenarios(3))
                lo, hi = b.opt.verify_risk(3, base, b.private.dense(row["coupling"], 27, F),
                                           b.private.dense(row["dual"], 7, F))
                self.assertEqual(lo, hi)
                total += mass * F(row["weight"]) * lo
        self.assertEqual(total, F(lock["exact"]))
