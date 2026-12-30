import unittest
import numpy as np
from . import sparse_eval as s

class OfficeTest(unittest.TestCase):
    def test_io(self):
        b=b'County Name|County GEOID|Neighbor Name|Neighbor GEOID\nA|01001|A|01001\n| |B|01003\nB|01003|A|01001\n'
        t,d=s.office.county(b,2)
        self.assertEqual(d["vertices"],2)
        np.testing.assert_array_equal(t,[[0,1],[1,0]])
        self.assertEqual(s.evaluate(t,t)["exact_payments"],30)
        with self.assertRaises(ValueError):
            s.office.county(b[:-14],2)
    def test_hops(self):
        t=np.abs(np.subtract.outer(np.arange(6),np.arange(6)))==1
        ok=s.evaluate(t,t)
        self.assertEqual(ok["two_hop_nonempty"],6)
        self.assertEqual(ok["two_hop_sets"],6)
        self.assertEqual(s.evaluate(~np.eye(6,dtype=bool),t)["two_hop_sets"],0)
    def test_bad_graph(self):
        for t in [np.eye(4,dtype=bool),np.zeros((3,1),bool),np.array([[0,1],[0,0]],bool)]:
            with self.assertRaises(ValueError):
                s.office.aggregate(t)
