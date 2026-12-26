from unittest import TestCase
from unittest.mock import patch

import numpy as np

from .......model import initialize
from ..protocol import ABSTAIN,packed,reserve
from . import protocol
from .protocol import affordable,control,guarantee,order,quote,read_count,run


class Floor(TestCase):
    def test_control(self):
        for k in range(513):
            self.assertEqual(read_count(control(k),512),k)
        for raw in (b"",b"\x00",b"\x00\x00\x00",b"\x09\x00"):
            with self.assertRaises(ValueError):
                read_count(raw,8)
        ix = order(packed(np.ones(512,bool)),512,True)
        self.assertEqual(ix[:4].tolist(),[0,256,128,384])
        self.assertEqual(np.sort(ix).tolist(),list(range(512)))
        np.testing.assert_array_equal(order(packed(np.ones(512,bool)),512,False),np.arange(512))

    def test_reserve(self):
        for n in (1,3,8,9,31,32,37,199,313,511,512):
            base = reserve(n,0)[0]
            for t in (0,1,n//2,n-1,n):
                for room in (0,14,28,69,70,315,350,420,1145,1984,5120,38172,205000):
                    cap = base+room
                    floor = guarantee(base,cap,t)
                    if floor:
                        self.assertLessEqual(quote(base,1,floor,floor),cap)
                    if floor<t:
                        self.assertGreater(quote(base,1,floor+1,floor+1),cap)
                    m = affordable(base,cap,t,1,floor)
                    self.assertGreaterEqual(m,floor)
                    if m<t:
                        self.assertGreater(quote(base,1,m+1,floor),cap)
                    if not m:
                        continue
                    for hits in set((0,m//2,m,floor)):
                        need = max(0,floor-hits)
                        more = affordable(base,cap,t,2,need)
                        total = max(m,more)
                        spent = quote(base,1+int(more>m),total,0)
                        self.assertLessEqual(spent,cap)
                        # Worst case all additional rows require full replies.
                        exact = min(total-hits,(cap-spent)//280)
                        self.assertGreaterEqual(hits+exact,floor)

    def test_ties(self):
        p = initialize(37,2,True,dtype=float)
        for n in (1,9,127,313,512):
            v = np.zeros((8,n,5))
            base = reserve(n,0)[0]
            for cap in (base-1,base,base+69,base+70,38*n,40*n,48*n,64*n,140*n,410*n):
                status,entry = run(v,np.ones(8),p,cap)
                self.assertLessEqual(entry["debit"],cap)
                self.assertTrue(np.isin(status,(0,ABSTAIN)).all())
                if cap<base:
                    self.assertFalse(entry["accepted"])
                    continue
                self.assertEqual((status==0).sum(),entry["floor"])
                if n==512 and cap==40*n:
                    self.assertEqual(entry["floor"],6)
        with patch.object(protocol,"receive",side_effect=TimeoutError),self.assertRaises(TimeoutError):
            run(v,np.ones(8),p,40*n)

    def test_order(self):
        p = initialize(89,2,True,dtype=float)
        rng = np.random.default_rng(842)
        x = rng.uniform(-1.,1.,(8,512,5))
        x[:,:64] = 0.
        with patch.object(protocol,"encode",return_value=(b"",0)),self.assertRaises(ValueError):
            run(x,np.ones(8),p,40*512)
        for cap in (40*512,120*512,380*512):
            answers = [run(x,np.ones(8),p,cap,mode)[0] for mode in (False,True)]
            common = (answers[0]!=ABSTAIN)&(answers[1]!=ABSTAIN)
            np.testing.assert_array_equal(answers[0][common],answers[1][common])
            if cap==380*512:
                self.assertTrue(common.all())
