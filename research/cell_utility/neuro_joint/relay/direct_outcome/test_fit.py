from unittest import TestCase

import numpy as np

from prefix import CUES
from .fit import DIM,authorized,centered,exact,examples,exposure,probability,unpack


class FitTests(TestCase):
    def test_first_only(self):
        msg = dict(role="user",content="CANCEL change refund")
        events = [dict(role="assistant",tool_calls=[dict(arguments=object())]),dict(role="tool",value=object()),msg]
        v = exposure(events)
        self.assertEqual(sum(unpack(v[0])),3)
        self.assertEqual(v[1],1)
        hidden = [dict(role="assistant",content=object(),tool_calls=[]),dict(role="tool",value=None),msg]
        self.assertEqual(exposure([*hidden,object(),None]),v)
        self.assertEqual(authorized(lambda:dict(role="user",content=" ".join(CUES)),accepted=True),bytes([255]*3))
        self.assertEqual(exposure([dict(role="assistant")]),(None,1))
        with self.assertRaises(ValueError):
            authorized(lambda:self.fail())
        with self.assertRaises(ValueError):
            authorized(lambda:dict(role="user",tool_calls=[{}]),accepted=True)
        with self.assertRaises(ValueError):
            unpack(bytes(4))

    def test_exact(self):
        rng = np.random.default_rng(1226)
        for n in (1,16,32,64):
            x = rng.integers(0,2,(n,DIM))
            for y in (rng.integers(0,2,n),np.zeros(n,np.int64),np.ones(n,np.int64)):
                w = centered(x,y)
                nums,d = exact(x,y)
                np.testing.assert_allclose(w,[c/d for c in nums],atol=1.e-12)
        coeff = [0]*DIM+[1]
        self.assertEqual(probability(bytes(3),(coeff,2)),(.5,False,True))
        self.assertEqual(probability(bytes(3),(coeff,3)),(1/3,True,False))
        self.assertEqual(probability(bytes(3),([0]*DIM+[-1],3)),(0.,True,False))

    def test_shuffled_by_task_and_domain(self):
        panels = [[dict(bits=bytes([i,domain,0]),success=i%2) for i in range(64)] for domain in (0,1)]
        for name,n in (("local",32),("mix",32),("source",32),("complement",32),("mix16",64),("local16",64)):
            x,y = examples(name,panels,False)
            moved,labels = examples(name,panels,True)
            self.assertEqual(len(x),n)
            self.assertFalse(np.array_equal(x,moved))
            np.testing.assert_array_equal(y,labels)
            np.testing.assert_array_equal(x[:,8],moved[:,8])
            np.testing.assert_array_equal(x[:,:2],moved[:,:2])
