import unittest

import numpy as np
from scipy.sparse import csr_matrix

from dialogue_data import VOCAB
from edit_input import projected
from edit_verify import augmented_rank,rounded


class NativeChecks(unittest.TestCase):
    def test_appended_label_rank(self):
        for d in (2,7,13):
            x = np.vstack([np.zeros((1,d),int),np.eye(d,dtype=int),np.zeros((1,d),int)])
            x = np.column_stack([x,np.ones(len(x),int)])
            y = x[:,0].copy()
            self.assertEqual(augmented_rank(np.column_stack([x,y])),d+1)
            y[-1] = 1
            self.assertEqual(augmented_rank(np.column_stack([x,y])),d+2)
        with self.assertRaises(ValueError):
            augmented_rank(np.array([[.5]]))

    def test_projection_and_constant(self):
        x = csr_matrix((np.ones(4),([0,1,1,1],[VOCAB,0,1,VOCAB])),shape=(2,VOCAB+1))
        for d in (64,256):
            z = projected(x,d)
            self.assertEqual(int(abs(z[0]).sum()),0)
            self.assertEqual(z.shape,(2,d))
            self.assertGreater(int(abs(z[1]).sum()),0)
            with self.assertRaises(ValueError):
                projected(x[:,:-1],d)
        with self.assertRaises(ValueError):
            projected(x,32)

    def test_quantization_boundary(self):
        u = np.array([[1,1],[-1,1],[0,1]])
        for coeff,expected in [(0.,[True]*3),(.5,[True]*3),(1.,[True,False,True])]:
            np.testing.assert_array_equal(rounded(u,np.array([coeff/(2**24),0.])),expected)
        with self.assertRaises(ValueError):
            rounded(u,np.array([9.,0.]))
        with self.assertRaises(ValueError):
            rounded(u,np.array([5.,4.]))
