from fractions import Fraction as Q
from unittest import TestCase

from . import replay as r


class Fees(TestCase):
    def test_trial(self):
        units=r.t.s.GRID
        row={k:[x*units]*2 for k,x in (("pilot",5),("active",52),("sent",57))}
        terms={"states":{"hidden":row}}
        out=r.accounting(terms,{"tree":"1","extra_choice":"3"},Q(4),Q(1))["hidden"]
        self.assertEqual(Q(out["lower"]),Q(52,64))
        self.assertEqual(Q(out["cpu"]),Q(57+20+156,64))
        self.assertEqual(Q(out["wire"]),Q(145*57,48*64))

    def test_no_lookahead(self):
        policy=r.b.fixed(8,3)
        bits=r.np.arange(128)%3==1
        prior=r.prev.masks(policy,bits)
        for t in range(128):
            changed=bits.copy()
            changed[t:]=~changed[t:]
            current=r.prev.masks(policy,changed)
            self.assertTrue(all(r.np.array_equal(m[:t+1],n[:t+1]) for m,n in zip(prior,current)))
