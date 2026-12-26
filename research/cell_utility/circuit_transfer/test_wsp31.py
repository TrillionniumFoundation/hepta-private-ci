import unittest
import json
import os
from pathlib import Path
from fractions import Fraction as F
import wsp31_review as w


class Signed(unittest.TestCase):
    def test_collision(self):
        e = [{1:F(1,2),2:F(1,2)}, {3:-1}, {3:1}, {}]
        v = [(0,0)]*3+[(0,2)]
        self.assertEqual(w.envelope(e,v),(0,0))
        self.assertEqual(w.recursive(e,v),(-1,1))

    def test_bad_graph(self):
        for e, b in (([{0:1}],[(0,1)]),([{}],[(1,0)]),([{},{}],[(0,1)])):
            with self.assertRaises(ValueError):
                w.envelope(e,b)

    def test_bounds(self):
        self.assertEqual(w.signed()["additional_certified_nonloss"],14)

    @unittest.skipUnless(os.getenv('W31'), 'exact public research snapshots required')
    def test_receipt(self):
        a,b,c = [Path(os.environ['W'+str(i)]) for i in (29,30,31)]
        self.assertEqual(w.audit(a,b,c),w.read(Path(__file__).with_name('wsp31_review.json')))
        cases = w.read(b/"POOLED_ENCLOSURE_FUNCTIONAL_QUALIFICATION_v2.json")["cases"]
        cases[0]["exact"]["J"]="0"
        with self.assertRaises(ValueError):
            w.pmfs(cases)
