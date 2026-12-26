from fractions import Fraction as F
import json
import unittest

from . import train, solver as s


class Proofs(unittest.TestCase):
    def test_error_sets(self):
        self.assertEqual(s.packing(set()), {})
        self.assertEqual(sum(s.packing({3, 5, 6}).values()), F(3, 2))
        self.assertEqual(sum(s.packing({1, 2, 4}).values()), 3)
        self.assertEqual(sum(s.packing({1, 6, 4}).values()), 2)
        self.assertEqual(sum(s.packing({2, 3, 6, 7}).values()), 1)
        with self.assertRaises(ArithmeticError):
            s.packing({0, 1})

    def test_early_leaves(self):
        families = list(s.families(3))
        self.assertEqual(len(set(families)), 677)
        for paths in families:
            self.assertTrue(all(not (p == q[:len(p)]) for p in paths for q in paths if p != q))
        counts = s.analyze_families()
        self.assertEqual(sum(counts.values()), 677)
        self.assertEqual(counts["3/40"], 3)

    def test_known_user_upper(self):
        mix, proof = s.optimize((3, 5, 6, 4), (1, 3, 1, 1))
        self.assertEqual(max(map(F, proof["public"])), F(1, 50))
        self.assertEqual(proof["upper"], proof["lower"])
        self.assertEqual(sorted(mix.values()), [F(2, 5), F(3, 5)])
        self.assertGreater(F(proof["slope"]), 0)

    def test_explicit_exposure(self):
        lock = json.loads((train.HERE/"lock.json").read_bytes())
        self.assertEqual(len(lock["certificates"]), 16)
        for record in lock["certificates"].values():
            info = record["proof"]
            self.assertEqual(info["upper"], info["lower"])
            self.assertEqual(F(info["upper"]), F(info["safe"]) + F(info["slope"]) / 50)
            self.assertLessEqual(max(map(F, info["public"])), s.s.LIMIT)
        example = lock["old_pending_cancel"]
        self.assertEqual(F(example["private"]), F(1, 50))
        self.assertEqual(F(example["revealed"]), F(1, 20))
        total, prob = F(0), F(0)
        for component in example["witness"]:
            t = train.prior.decode(component["tree"], 3, (3, 5, 6, 4))
            weight = F(component["probability"])
            prob += weight
            rows = component["responses"]
            for j in range(3):
                for letter, expected in zip("CER", s.s.FIRST, strict=True):
                    self.assertEqual(sum(F(z["mass"]) for z in rows if z["sequence"][j] == letter),
                                     expected)
            for row in rows:
                seq = tuple("CER".index(k) for k in row["sequence"])
                act = s.opt.terminal(t, 0, seq)
                self.assertEqual(act in s.s.c.env.WRITES, row["error"])
                total += weight * F(row["mass"]) * int(row["error"])
        self.assertEqual(prob, 1)
        self.assertEqual(total, F(1, 20))
