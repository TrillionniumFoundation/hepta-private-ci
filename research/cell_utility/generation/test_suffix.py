import unittest
import numpy as np
from .counts import MODEL,update
from .data import BASE,project,END,BOS
from .predict import probabilities
from .suffix import keys,hash_codes,counts_by_order,predictions,merge,suffix


class SparseSuffix(unittest.TestCase):
    def test_anchored(self):
        p = project([[(4,b"ab")],[(6,b"xyztuv")]])
        k = keys(p)
        self.assertEqual(suffix(k,1)[0],BOS*512+97)
        self.assertEqual(suffix(k,2)[2],97*512**2+98*512+END)
        self.assertEqual(suffix(k,1)[3],BOS*512+120)
        for i,j in [(2,2),(5,3)]:
            self.assertTrue(np.array_equal(hash_codes(k)[i]>>9,p.ids[j]-BASE[j]))

    def test_replicate(self):
        p = project([[(1,b"ab"),(1,b"ac"),(2,b"")],[(2,b"xyztuv")]])
        m = np.zeros(MODEL,dtype=np.int64)
        update(m,p)
        k = keys(p)
        table = counts_by_order(np.unique(k,return_counts=True))
        u = project([[(3,b"aaaa"),(4,b"")],[(9,b"ac")]])
        dense = probabilities(m,m.sum(axis=1),u.ids,u.answer)
        sparse = predictions(table,keys(u),1)
        self.assertTrue(np.array_equal(dense["five"],sparse["hashed"]))
        self.assertTrue(np.array_equal(sparse["hashed"],sparse["scaled"]))

    def test_support(self):
        a = np.unique(np.array([1,4,4,5]),return_counts=True)
        b = np.unique(np.array([0,1,3,4]),return_counts=True)
        before = merge([a,b])
        after = merge([before,b],[1,-1])
        self.assertEqual(after[0].tolist(),a[0].tolist())
        self.assertEqual(after[1].tolist(),a[1].tolist())
        with self.assertRaises(ValueError):
            merge([a,b],[1,-1])
