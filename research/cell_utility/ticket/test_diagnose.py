from unittest import TestCase
from itertools import product
import numpy as np
from .source import parse, inputs, K, D
from .diagnose import replay, subspace, restrict, replace_head, codes
from .fit import analytic, infer, hidden, stats, ridge


def examples():
    names=["","book_tickets","find_movies"]
    def agent(steps):
        seq=[]
        for n in steps:
            seq.extend([dict(speaker="user",text="movie",apis=[] if n==0 else [dict(name=names[n])]),
                        dict(speaker="assistant",text="now?")])
        return dict(utterances=seq)
    return parse([agent(s) for length in range(1,6) for s in product(range(3),repeat=length)])


class Diagnostic(TestCase):
    def test_endogenous_history(self):
        part=examples()
        w=np.zeros((D,K))
        w[-1,0]=1
        w[0,1]=2
        w[1,3]=2
        w[3,0]=2
        clean,masked,self_fed=replay((None,w),part)
        self.assertTrue(np.array_equal(clean[:,0],self_fed[:,0]))
        self.assertFalse(np.array_equal(clean[:,1],self_fed[:,1]))
        self.assertFalse(np.array_equal(masked[:,1],self_fed[:,1]))
        self.assertEqual(int(self_fed[:,0].sum()),5)

    def test_subspace_and_head(self):
        x,y=inputs(examples(),0)
        x=x.astype(float)
        blocks=[(x[:200],y[:200]),(x[200:],y[200:])]
        u=subspace(blocks)
        for seed in (2,41):
            for b,w in [restrict(blocks,seed),analytic(blocks,"direct",seed)]:
                fit=u@np.linalg.lstsq(u,b,rcond=1e-10)[0]
                np.testing.assert_allclose(x@fit,x@b,atol=1e-7,rtol=1e-7)
                _,h=replace_head(blocks,b)
                np.testing.assert_allclose(h,ridge(*stats(hidden(x,b),y)),atol=1e-9)
        p=codes(blocks,83)
        self.assertEqual(p[0].shape,(D,48))
        self.assertEqual(len(infer(p,x)),len(y))
        x[5,:2]=1
        with self.assertRaises(ValueError):
            codes(blocks,83)
