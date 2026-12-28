import json
import unittest

import numpy as np
from scipy.sparse import csr_matrix

from .sparse_panel import HERE,fit,N,rounded,check,root,pack,trunc,OFFSET
from prefix import Q


class Results(unittest.TestCase):
    def test_readback(self):
        s = json.loads((HERE/"sparse_results.json").read_bytes())
        source = json.loads((HERE/"sparse_checks.json").read_bytes())
        upstream = json.loads((fit.HERE/"results.json").read_bytes())
        self.assertEqual(root(source["meta"]),s["meta"])
        self.assertEqual(s["weights"],json.loads((fit.HERE/"frozen.json").read_bytes())
                         ["heads"]["cross"]["weights"])
        for key,n in [("dev",24363),("test",42297)]:
            a = s[key]
            b = upstream[key]["binary"]["cross"]
            self.assertEqual(a["rows"],n)
            self.assertEqual(a["scores"],2*n)
            self.assertEqual(a["correct"],n-b["missed"]-b["extra"]-b["ties"])
            self.assertEqual(a["output"],n*16)
            self.assertEqual(a["protected"],n)
            self.assertEqual(a["changed"],0)
            self.assertEqual(a["bytes"],8*a["terms"]+OFFSET*a["packets"])
            self.assertLessEqual(a["max_terms"],324)

    def test_unsafe_margin(self):
        w = np.zeros((N,2),dtype=np.int64)
        w[0,0] = Q
        x = np.zeros((3,N))
        x[:,-1] = 1
        x[:,0] = [1.e-10,-1.,1.]
        x = csr_matrix(x)
        fixed = rounded(x)
        self.assertEqual(fixed.nnz,5)
        pack(fixed,w)
        expected = trunc(fixed@w)
        counts = check(x,w,expected)
        self.assertEqual(counts["withheld"],1)
        self.assertEqual(counts["changed"],1)
        self.assertEqual(counts["unsafe_changes"],0)
