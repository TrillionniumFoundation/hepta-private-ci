import json
from pathlib import Path
import unittest
from fractions import Fraction as F
from hashlib import sha256
import e6_policy as e

HERE = Path(__file__).resolve().parent


class Policies(unittest.TestCase):
    def test_sealed(self):
        self.assertEqual(sha256((HERE/"e6_hard.json").read_bytes()).hexdigest(),e.LOCK)
        old = json.loads((HERE/"e6_policy_old.json").read_bytes())
        fresh = json.loads((HERE/"e6_policy_fresh.json").read_bytes())
        self.assertEqual([old["lock"],fresh["lock"]],[e.LOCK]*2)
        self.assertEqual(old["runtime"],fresh["runtime"])
        self.assertEqual(fresh["seeds"],list(e.SEEDS))
        self.assertEqual(old["columns"],fresh["columns"])
        self.assertEqual(old["train"]["historical_checks"]+old["selection"]["historical_checks"],132)
        for q in (old,fresh):
            self.assertFalse(q["independent_law"] or q["adopted"])

    def test_summary(self):
        old = json.loads((HERE/"e6_policy_old.json").read_bytes())
        fresh = json.loads((HERE/"e6_policy_fresh.json").read_bytes())
        for group,n in ((old["train"],32),(old["selection"],16),(fresh["fresh"],128)):
            self.assertEqual(group["n"],n)
            rows = group["rows"]
            self.assertEqual(len(rows),14)
            self.assertEqual(rows["e6"],rows["zero147"])
            self.assertEqual(group["counts"]["worlds_prepared"],n)
            for name,v in rows.items():
                self.assertAlmostEqual(v[0]-.25*v[1]-.01*v[2],v[3],places=13)
                self.assertAlmostEqual(v[3]-rows["e6"][3],v[4],places=13)
                self.assertAlmostEqual(v[3]+.01,v[5],places=13)
                self.assertLessEqual(v[7],v[6])
                self.assertIn(v[8],range(n+1))
                self.assertEqual(v[9],v[4]>0 and v[6]==0)
                self.assertLess(v[5],0)
            for k in e.ARMS:
                self.assertEqual(rows["hard_"+k][10],rows["direct_"+k][10])
        self.assertEqual([old["train"]["rows"]["hard_"+a][9] for a in e.ARMS],[True]*3)
        for a in (old["selection"],fresh["fresh"]):
            self.assertFalse(any(v[9] for v in a["rows"].values()))
        self.assertTrue(all(v["hard_wait"]>0 for v in fresh["block_gain"].values()))
        self.assertEqual(fresh["fresh"]["rows"]["hard_wait"][7],4)

    def test_fingerprints(self):
        world = dict(a=1,b=2,id="old")
        self.assertEqual(e.fingerprint(world),e.fingerprint(dict(world,id="new")))
        self.assertNotEqual(e.fingerprint(world),e.fingerprint(dict(world,a=2)))
        t = {k:F(1,3) for k in ("mean","cvar","J","calls","optimal_eta")}
        self.assertNotEqual(e.exact_id(t),e.exact_id(dict(t,calls=F(1,3)+F(1,1<<400))))
