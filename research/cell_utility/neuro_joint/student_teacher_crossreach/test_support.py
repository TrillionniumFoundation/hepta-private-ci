"""Current support may disappear behind a veto or a longer layer."""
import unittest
import numpy as np
from .support import seen


class Layers(unittest.TestCase):
    def test_any_support(self):
        rows = np.array([[1,2,3,4,5,6,0],[1,7,8,9,10,11,1]],dtype=np.uint8)
        requests = np.array([[0]*6,[1,0,0,0,0,0],[1,2,8,0,0,0],[0,0,8,4,0,0]])
        self.assertEqual(np.stack(seen(rows,requests)).astype(int).tolist(),
                         [[0,0,0,1],[0,0,1,1],[0,1,1,1]])

    def test_no_support(self):
        rows = np.array([[1,2,3,4,5,6,1]])
        self.assertFalse(np.stack(seen(rows,rows[:,:6])).any())
