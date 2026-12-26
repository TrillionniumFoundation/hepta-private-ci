from unittest import TestCase
import numpy as np
from .fit import bias,bp,stats,hidden,digest
from .source import K,D
from .stream import State,init,insert,remove,fresh,history,rows
from .test_diagnose import examples


class Ledger(TestCase):
    def setUp(self):
        rng=np.random.default_rng(900)
        self.blocks=[(bias(rng.normal(size=(40,D-1))),rng.integers(0,K,40)) for i in range(9)]
        self.p=bp(self.blocks[:2],41)

    def test_change(self):
        b=self.p[0]
        a,p=init(b,self.blocks,[0,1])
        digest0=digest(p)
        for i in range(2,9):
            insert(a,i,self.blocks[i])
        for i in (2,1,5):
            remove(a,[i])
        keep=[0,3,4,6,7,8]
        r,_=init(b,self.blocks,reversed(keep))
        r.check(a)
        x=np.vstack([self.blocks[i][0] for i in keep])
        y=np.concatenate([self.blocks[i][1] for i in keep])
        g,c=stats(hidden(x,b),y)
        np.testing.assert_array_equal(a.g,g)
        np.testing.assert_array_equal(a.c,c)
        self.assertEqual(digest0,digest(p))

    def test_atomic(self):
        b=self.p[0]
        a,_=init(b,self.blocks,[0,1])
        r,_=init(b,self.blocks,[1,0])
        for bad in ([0,0],[1,0],[0,2]):
            with self.assertRaises(ValueError):
                a.drop(bad)
            r.check(a)
        with self.assertRaises(ValueError):
            insert(a,1,self.blocks[0])
        r.check(a)

    def test_no_mutation(self):
        a=digest(self.p)
        self.assertNotEqual(a,digest(fresh(self.p,self.blocks[-1],41,8)))
        self.assertEqual(a,digest(self.p))
        q=examples()
        raw,clean=rows(self.p,history([q,q],set(q["keys"][:2])))
        self.assertEqual(len(raw),2*len(q["keys"]))
        self.assertEqual(len(set(q['keys'][:2])),1)
        self.assertEqual(len(clean),4)
