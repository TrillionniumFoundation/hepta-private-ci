from unittest import TestCase

import numpy as np

from . import score as s


class Scores(TestCase):
    def test_reference(self):
        x=np.zeros((1,7,85),dtype=np.int64)
        x[0,:,0]=[0,1,4,2,0,3,4]
        q=np.zeros((3,85),dtype=np.int64)
        q[:,0]=[-1,0,1]
        self.assertEqual(s.scores(x,q).argmax(axis=2).ravel().tolist(),[0,0,2])
        x[0,0,0]=5
        with self.assertRaises(ArithmeticError):
            s.scores(x,q)
