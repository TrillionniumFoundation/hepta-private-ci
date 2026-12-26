from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest
import admit as a
import admit_eval as e


class Host:
    @staticmethod
    def call(wire,n):
        if n!=16:
            raise ValueError("test layout")
        return 0,a.reference(wire)


def record(name):
    return json.loads((a.HERE/name).read_bytes())


class Pilot(unittest.TestCase):
    def test_early(self):
        p = e.even(175,14)+[0]
        z = e.even(101475-175,14)+[0]
        pilot = a.reference(a.pack(p))
        self.assertEqual(pilot[0],0)
        self.assertEqual(pilot[-1],1)
        r = a.Epoch(Host())
        self.assertTrue(r.pilot(list(enumerate(p))))
        r.finish(list(enumerate(z)))
        self.assertEqual(r.use(),0)
        self.assertEqual(r.withdraw(14),1)
        self.assertEqual(r.use(),1)
        self.assertEqual(r.versions,b"\1")
        with self.assertRaises(ValueError):
            r.withdraw(13)

    def test_state(self):
        row = list(enumerate([8]*15))
        r = a.Epoch(Host())
        for bad in (row[::-1],row+row,row[:-1],[(0,17)]+row[1:],[(False,1)]+row[1:]):
            with self.assertRaises(ValueError):
                r.pilot(bad)
        with self.assertRaises(ValueError):
            r.finish(row)
        with self.assertRaises(ValueError):
            r.withdraw(0)
        self.assertFalse(r.pilot(row))
        self.assertEqual(r.use(),0)
        with self.assertRaises(ValueError):
            r.finish(row)
        with self.assertRaises(ValueError):
            r.pilot(row)

    def test_bound(self):
        b = a.pilot_bound()
        self.assertLess(F(b["miss"])+F("0.028825"),F(3,100))
        self.assertLess(F(b["null_continue"]),F(13,10**17))
        self.assertLess(F(b["null_expected"]),F(241))

    def test_replica(self):
        x,y = (record("admit_"+name+".json") for name in ("local","other"))
        for q in (x,y):
            self.assertGreater(q.pop("clock")["median"]["native"],0)
            self.assertEqual(q["analytical"],a.pilot_bound())
            self.assertEqual(q["thresholds"]["positions"],52992)
            self.assertEqual(q["rejected"],280)
            self.assertEqual(len(q["panels"]),13)
            self.assertFalse(q["production"])
            for rec in q["panels"].values():
                self.assertEqual(rec["runs"],8192)
                self.assertEqual(sum(rec["full"]),8192)
                self.assertEqual(rec["entries"],240*8192+rec["advance"]*15*8176)
        self.assertEqual(x,y)

    @unittest.skipUnless(os.environ.get("HIA") and os.environ.get("CC_HIA"),"fixed compiler required")
    def test_original_run(self):
        q = record("admit_local.json")
        now = e.verify(Path(os.environ["HIA"]),Path(os.environ["CC_HIA"]))
        q.pop("clock")
        now.pop("clock")
        self.assertEqual(now,q)
