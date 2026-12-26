from fractions import Fraction as F
import itertools
import json
import os
from pathlib import Path
import unittest

import ballot as b


def prob(bits,votes,r):
    p = F(1)
    for bit,v in zip(bits,votes,strict=True):
        q = b.response(v,r)
        p *= q if bit else 1-q
    return p


class Laws(unittest.TestCase):
    def test_symmetry_and_replace(self):
        for r in b.LEVELS:
            for m in range(-100,101):
                p = b.central(m,r)
                self.assertTrue(0<p<1)
                self.assertEqual(p,1-b.central(-m,r))
                for j in range(m-2,m+3):
                    q = b.central(j,r)
                    self.assertLessEqual(q,r*p)
                    self.assertLessEqual(1-q,r*(1-p))
                    if m>=1 and j==m-2:
                        self.assertEqual(1-q,r*(1-p))

    def test_local_edges(self):
        for r,v,u in itertools.product(b.LEVELS,range(-1,2),range(-1,2)):
            p,q = b.response(v,r),b.response(u,r)
            self.assertTrue(p<=r*q and 1-p<=r*(1-q))
            self.assertEqual(p,1-b.response(-v,r))

    def test_all_small_outcomes(self):
        for n in range(6):
            for votes in itertools.combinations_with_replacement((-1,0,1),n):
                cnt = tuple(votes.count(v) for v in (-1,0,1))
                for r in b.LEVELS:
                    val = F()
                    for bits in itertools.product((0,1),repeat=n):
                        val += prob(bits,votes,r)*F(1+b.sign(2*sum(bits)-n),2)
                    self.assertEqual(val,b.majority(cnt,r))
                    self.assertEqual(val,1-b.majority(cnt[::-1],r))

    def test_nuisance_ties(self):
        # At infinite ratio nonzero reports are exact, but empty slots still randomize.
        self.assertEqual(b.majority((0,1,1),F(3)),F(5,8))
        self.assertEqual(b.majority((0,1,1),F(10**6)),F(1,4)+F(500000,1000001))
        self.assertEqual(b.central(0,F(9)),F(1,2))

    def test_contract(self):
        for val in (0,1.5,F(1,2),True):
            with self.assertRaises(ValueError):
                b.central(1,val)
        for val in (True,-2,1.0,None):
            with self.assertRaises(ValueError):
                b.response(val,F(1))
        for counts in ((15,15),(-1,0,2),(False,1,2)):
            with self.assertRaises(ValueError):
                b.majority(counts,F(2))


class Replay(unittest.TestCase):
    def test_aggregates(self):
        data = json.loads(Path(__file__).with_name("ballot.json").read_bytes())
        self.assertTrue(data["public_simulation"] and not data["release"])
        self.assertEqual(sum(r["positions"] for r in data["folds"]),3914)
        for result in data["summary"].values():
            self.assertEqual(result["central/1"],result["local/1"])
            for policy in result.values():
                self.assertEqual(F(policy["balanced"])+F(policy["regret"]),
                                 F(result["oracle"]["balanced"]))
        primary = data["summary"]["own-all/component"]
        self.assertGreater(F(primary["central/3"]["balanced"]),F(primary["baseline"]["balanced"]))
        self.assertLess(F(primary["local/3"]["balanced"]),F(primary["baseline"]["balanced"]))
        self.assertEqual(F(primary["proposal"]["wrong"]),6)

    @unittest.skipUnless(os.getenv("TAU"),"requires public archives")
    def test_reproduce(self):
        expected = json.loads(Path(__file__).with_name("ballot.json").read_bytes())
        self.assertEqual(b.run(Path(os.environ["TAU"])),expected)


if __name__=="__main__":
    unittest.main()
