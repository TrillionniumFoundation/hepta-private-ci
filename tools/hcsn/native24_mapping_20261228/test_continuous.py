import unittest
from fractions import Fraction as F
import tempfile

import numpy as np
from .limits import bounds,upper_rational
from .continuous import packed,Readout,stress,compare
from .transfer import upper


class NumericScope(unittest.TestCase):
    def test_exact_envelope(self):
        self.assertEqual(upper_rational(F(0)),F(23,48))
        self.assertLess(F(bounds()['upper']),F(991598,1000000))
        for j in range(-19,14):
            mu = F(j,20)
            self.assertLess(abs(upper(float(mu))-float(upper_rational(mu))),2.e-14)

    def test_input(self):
        for v in [np.nan,np.inf,-4.0001,2.**-31]:
            with self.assertRaises(ValueError):
                packed(np.full((1,5),v,dtype='<f4'))
        with self.assertRaises(ValueError):
            packed(np.ones((1,5)))
        with self.assertRaises(ValueError):
            packed(np.ones((1,6),dtype='<f4'))

    def test_hia(self):
        try:
            from hepta.hia_agent_assembly import assemble_program
        except ImportError:
            self.skipTest("requires pinned HIA compiler on PYTHONPATH")
        with tempfile.TemporaryDirectory() as tmp:
            _,check = compare(Readout(tmp),stress())
            self.assertEqual(check['words'],1000040)
