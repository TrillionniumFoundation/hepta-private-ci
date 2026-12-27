from fractions import Fraction as F
from unittest import TestCase
from .counts import owner,CELLS,deliver,condition
from ..direct_cancel_graph.edges import summarize,merge
from ..direct_cancel_cells.model import probabilities,loss


class Test(TestCase):
    def test_refinement(self):
        for k in map(str,range(200)):
            for n in CELLS[1:]:
                self.assertEqual(owner(k,n)%(n//2),owner(k,n//2))
        keys = [(str(i),{("F","2024-05-16"):"on time"}) for i in range(40)]
        minimum = 1
        for n in CELLS:
            a,policies,_,_ = condition(keys,"full",0,42,n,None)
            self.assertEqual(a["unique"],1)
            self.assertGreaterEqual(a["counted"],minimum)
            self.assertLessEqual(a["counted"],n)
            minimum = a["counted"]

    def test_messages(self):
        for n in CELLS:
            raw = [summarize({} if i%2==1 else {(str(i),"2024-05-16"):"cancelled"}) for i in range(n)]
            ring,total,cost = deliver(raw,1000)
            self.assertEqual(cost["dense"],92*(n-1))
            self.assertEqual(cost["ring"],46*n if n>1 else 0)
            self.assertEqual(total,[merge(raw)]*n)
            self.assertEqual(ring,raw if n==1 else [merge([raw[i],raw[i-1]]) for i in range(n)])

    def test_replication(self):
        row = lambda k:probabilities("2024-05-16",[("period",{"3":(k,0,0)})])
        for k in CELLS:
            self.assertEqual(row(k)[0]-row(1)[0],F(2*(k-1),4*(k+3)))
        self.assertGreater(loss(row(32),"decline"),loss(row(1),"decline"))
        self.assertLess(loss(row(32),"refer"),loss(row(1),"refer"))