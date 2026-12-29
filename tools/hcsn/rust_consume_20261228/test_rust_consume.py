import unittest
import numpy as np
from .exercise import UNIT, quant, oracle
from .crates import materialize
from tempfile import TemporaryDirectory
from pathlib import Path


class RustBridgeTest(unittest.TestCase):
    def test_truncation(self):
        h=np.array([[1],[-1],[3],[-3]],dtype='<i8')
        np.testing.assert_array_equal(oracle(h,np.array([[.5]]),np.array([0.])),[[0],[0],[1],[-1]])

    def test_range(self):
        for x in [8.01,np.inf,np.nan,-9.]:
            with self.assertRaises(ValueError):
                quant(np.array([x]))
        self.assertEqual(quant(np.array([1.5/UNIT]))[0],2)
        with self.assertRaises(ArithmeticError):
            oracle(np.full((1,1024),8*UNIT,dtype='<i8'),np.full((1,1024),8.),np.array([0.]))

    def test_missing(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                materialize(Path(tmp),[],{'hepta-types/../invalid':'0'}, {})
            with self.assertRaises(RuntimeError):
                materialize(Path(tmp),[],{'hepta-types/src/lib.rs':'0'}, {'hepta-types/src/lib.rs':'wrong'})
