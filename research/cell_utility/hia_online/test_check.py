import hashlib
import json
import unittest

from prefix import Q
from .check import HERE, MAX, cases, rational, wire


class Diagonal(unittest.TestCase):
    def test_half_to_even(self):
        self.assertEqual(rational([0,0,0,0,1],[1,3,5,7,0],1,5),[0,2,2,4,Q//2])

    def test_roundtrip_prior_and_bound(self):
        p = [0,1,2,Q]
        self.assertEqual(rational([0]*4,p,MAX,2),p)
        self.assertEqual(max(rational([MAX,0],[Q,0],1,2)),Q)
        self.assertEqual(len(wire([MAX]*1024,[Q]*1024,MAX,16)),8208)
        with self.assertRaises(ValueError):
            wire([1,1],[0],1,2)

    def test_coverage(self):
        checks = cases([(i,i%8) for i in range(19)])
        digest = hashlib.sha256((HERE/"diagonal.hepta").read_bytes()).hexdigest()
        report = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(digest,report["source"])
        self.assertEqual(len(checks),report["cases"])
        self.assertEqual(sum(len(c[-1])//4 for c in checks),report["scores"])
        self.assertEqual(sum(c[3]!=0 for c in checks),12)
