from collections import Counter
import unittest
import numpy as np

from . import alias_transfer as t


class Transfer(unittest.TestCase):
    def test_parse(self):
        words=["monday","tuesday","wednesday","thursday"]
        idx={t.digest(w.encode()):i for i,w in enumerate(words)}
        rows=[b"  2 License", b"100 00 n 03 MONDAY 0 tuesday 1 unknown 0 000 | text",
              b"104 02 a 02 monday(p) 1 thursday(ip) 3 000 | unused"]
        c,p=t.relation(rows,idx)
        self.assertEqual(c,Counter({0:2, 1:1, 3:1}))
        self.assertEqual(p,{(0,1),(0,3)})

    def test_sparse_reference(self):
        tmat=np.array([[0,1,0],[1,0,0],[0,0,0]],dtype=bool)
        covered=np.array([True,True,False])
        mask=~np.eye(3,dtype=bool)
        pts=np.array([3,6,0])
        result=t.assess({"m":mask},{"m":(mask@pts).tolist()},pts,tmat,covered)
        self.assertEqual(result["positive_rows"],2)
        r=result["reports"]["m"]
        self.assertEqual(r["unknown_pairs"],2)
        self.assertEqual(r["strict_set"],0)
        self.assertEqual(r["restricted_set"],2)
        self.assertEqual(r["accidental_total"],2)

    def test_empty(self):
        mask=np.zeros((3,3),dtype=bool)
        truth=~np.eye(3,dtype=bool)
        pts=np.array([1,2,3])
        result=t.assess({"empty":mask},{"empty":[0,0,0]},pts,truth,np.ones(3,dtype=bool))
        self.assertEqual(result["reports"]["empty"]["missed_pairs"],3)
        self.assertEqual(result["reports"]["empty"]["strict_set"],0)
