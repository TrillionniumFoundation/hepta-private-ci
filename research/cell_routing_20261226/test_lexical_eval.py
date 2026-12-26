from fractions import Fraction as F
import unittest

import numpy as np
from scipy.sparse import csr_matrix

from lexical_eval import Q,certificate


class IntegerCertificate(unittest.TestCase):
    def test_rational_bounds(self):
        a = csr_matrix([[1,0],[1,1],[1,0],[1,1]],dtype=np.int64)
        b = np.array([0,1,1,1],np.uint8)
        def objective(x,y):
            return (x*x+(x-1)**2+2*(x+y-1)**2+4*(x*x+y*y))/2
        # 8x+2y=3, 2x+6y=2.
        best = objective(F(7,22),F(5,22))
        for w in ([.125,.25],[.9,.1],[.32,.228],[0.,0.]):
            z,r = certificate(a,b,np.array(w))
            x,y = [F(int(t),Q) for t in z]
            self.assertEqual(F(r["objective"]),objective(x,y))
            self.assertGreaterEqual(F(r["gap"]),objective(x,y)-best)
            if r["relative"] is not None:
                self.assertLessEqual(objective(x,y)/best-1,F(r["relative"]))

    def test_bad_inputs(self):
        y = np.zeros(2)
        for value in (2,-1,9):
            with self.assertRaises(ValueError):
                certificate(csr_matrix([[value],[1]],dtype=np.int64),y,np.zeros(1))
        for w in (np.nan,1e30):
            with self.assertRaises(ValueError):
                certificate(csr_matrix([[1],[0]],dtype=np.int64),y,np.array([w]))
