from fractions import Fraction
import json
from pathlib import Path
import unittest
import numpy as np

from .environment import cohort,T,DEN
from .recover import visible,mixture,regenerate,ROOT,PIN
from .run import sha


class Audit(unittest.TestCase):
    def test_different_time_indexes(self):
        c = cohort(99,4,1)
        a = np.argmax(np.concatenate([np.zeros((12,T,1)),c.legal],axis=2),axis=2).astype("i1")
        offers,gross,paid = visible(c,a)
        values,report = c.score(a)
        np.testing.assert_array_equal(values,gross-paid)
        self.assertEqual(int(gross.sum())/DEN,report["gross"])
        direct = np.stack([c.frame(t,a[:,:t])[0] for t in range(T)],axis=1)
        np.testing.assert_array_equal(offers,direct)
        q = mixture(offers,c.lag)
        entry,peak = regenerate(c,offers,q)
        self.assertLess(peak,1.e-13)
        self.assertEqual(entry.shape,(36,12,4,2))

    def test_resolution(self):
        lock = json.loads((ROOT/"summary.json").read_bytes())
        self.assertEqual(lock["protocol"],PIN)
        self.assertFalse(lock["approved"])
        self.assertEqual(lock["initial"],lock["restored"])
        physical = json.loads((ROOT/"restoration.json").read_bytes())
        self.assertEqual(physical["words"],(108+192)*36*8200)
        self.assertEqual(physical["restored"],lock["initial"])

    def test_one_difference(self):
        margin = json.loads((ROOT/"margin.json").read_bytes())
        validation = json.loads((ROOT/"validation.json").read_bytes())
        hold = json.loads((ROOT/"heldout.json").read_bytes())
        self.assertEqual(validation["paired"]["external"]["changed"],0)
        self.assertEqual(hold["paired"]["external"]["changed"],1)
        self.assertEqual(hold["paired"]["external"]["sum_units"],-int(margin["external_payoff"]*DEN))
        self.assertLessEqual(margin["physical_f32"],0.)
        self.assertGreater(margin["external_f32"],0.)

    def test_sign(self):
        margin = json.loads((ROOT/"margin.json").read_bytes())
        for key in ("external","physical"):
            stats = margin["enclosure"][key]
            value = Fraction(stats["exact"])
            self.assertGreater(value,0)
            self.assertTrue(stats["uncertain"])
            self.assertLessEqual(abs(margin[key+"_f32"]-float(value)),stats["bound"])
            self.assertLess(abs(margin[key+"_f64"]-float(value)),1.e-14)

    def test_evidence(self):
        review = json.loads((ROOT/"checked.json").read_bytes())
        self.assertEqual(review["support"],sha(Path(__file__).with_name("recover.py").read_bytes()))
        self.assertEqual(review["decisions"],(108*7+(108+192)*10)*36)
        self.assertTrue(review["full"] and review["hia"])
        self.assertFalse(review["approved"])
        for panel in review["verified"].values():
            for record in panel.values():
                self.assertEqual(record.get("original_layout_mismatches",record["discrepancies"]),0)
