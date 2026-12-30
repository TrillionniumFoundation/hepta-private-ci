import unittest
import numpy as np
from .alias_ceiling import boundary,partitions


class TestBound(unittest.TestCase):
    def test_number(self):
        for n,b in enumerate([1,1,2,5,15,52,203]):
            self.assertEqual(b,len(set(partitions(n))))
    def test_chain(self):
        t=np.array([[0,1,0],[1,0,1],[0,1,0]],bool)
        b=boundary(t)
        self.assertEqual([b[k] for k in ["positive_exact_max","min_pair_edits","missing_end_triples"]],[1,1,1])
        self.assertEqual(b["max_f1"],.8)
    def test_full_small(self):
        i,j=np.triu_indices(4,1)
        for bits in range(64):
            t=np.zeros((4,4),bool)
            t[i,j]=t[j,i]=(bits>>np.arange(6))&1
            b=boundary(t)
            exact=best=0
            loss=10
            for p in partitions(4):
                r=np.equal.outer(p,p)&~np.eye(4,dtype=bool)
                exact=max(exact,int(((r==t).all(1)&t.any(1)).sum()))
                best=max(best,2*(r&t).sum()/max(1,r.sum()+t.sum()))
                loss=min(loss,(r^t).sum()//2)
            self.assertEqual((b["positive_exact_max"],b["min_pair_edits"],b["max_f1"]),(exact,loss,best))
