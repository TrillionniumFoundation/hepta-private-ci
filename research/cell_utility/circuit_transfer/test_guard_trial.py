from itertools import product
import unittest
import numpy as np

from guard_trial import split, measure, verify
from teachers import Study, prefix


class Retain(unittest.TestCase):
    def test_universal(self):
        for i,j,y in product(range(3), range(3), range(4)):
            old, new = np.array([i]), np.array([j])
            view = split(old, new)
            a, b = int(view["keep_tools"][0]), int(view["keep_reply"][0])
            self.assertEqual((i==y)+(j==y), (a==y)+(b==y))
            if y != 0 and i == y:
                self.assertEqual(a, y)
            if y == 0 and i == y:
                self.assertEqual(b, y)
            self.assertEqual(a, i if i else j)
            self.assertEqual(b, j if i else i)

    def test_unequal_groups(self):
        study = Study("airline", (), {"a":0, "b":0, "c":1}, {}, {})
        truth = np.array([0,1,0,1,2,2])
        r = np.array([0,1,0,2,0,1])
        d = np.array([2,0,1,1,2,0])
        rows = [prefix.Step(k,str(i),"test",False,(0,)*64,int(y),False)
                for i,(k,y) in enumerate(zip("aabbcc",truth))]
        data = {k: measure(study,rows,truth,r,p,6) for k,p in split(r,d).items()}
        ref = measure(study,rows,truth,r,r,6)
        verify(data,ref)
        self.assertEqual(data["keep_tools"]["lost_reply"],2)
        self.assertEqual(data["direct"]["lost_tool"],1)
        self.assertEqual(data["keep_tools"]["gain_tool"],1)
        data["keep_reply"]["changed"] += 1
        with self.assertRaises(ValueError):
            verify(data,ref)

    def test_input(self):
        for value in (np.array([-1]), np.array([1,2]), np.array([1.0])):
            with self.assertRaises(ValueError):
                split(value, np.array([0]))
