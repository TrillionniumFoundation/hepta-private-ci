from itertools import product
from math import nextafter
from unittest import TestCase

import numpy as np

from ..delayed_mix.ledger import UNIT,actual
from ..delayed_mix.replay import MODES
from .kernel import ERROR,FALLBACK,M,Q,formula,packet
from .scoring import evaluate
from .session import LIMIT,MAX_KEY,SLOT,WIDTH,Window,project,upward


def state(s):
    return s.slots.tobytes(),s.balance,s.total.tobytes(),s.next,s.closed


class WindowTests(TestCase):
    def test_arithmetic(self):
        values = (0.,nextafter(0.,1.),.25,nextafter(.5,0.),.5,nextafter(.5,1.),nextafter(1.,0.),1.)
        for p,q,b in product(values,values,(0,1,Q,2*Q,M//50,M)):
            _,l,h,_ = packet(p,q,b)
            self.assertLessEqual(l,q*Q)
            self.assertGreaterEqual(h,q*Q)
            s,a,c,fallback,_ = project(p,q,b,formula)
            if fallback or b==0:
                self.assertEqual(s,q)
            for label,upper in enumerate((a,c)):
                self.assertLessEqual(actual([s],[q],np.array([label]))*M,upper*UNIT)
            self.assertLessEqual(max(a,c),b)
        self.assertEqual(formula(Q,Q//2,Q//2+1,1),FALLBACK)
        self.assertEqual(formula(Q,1,0,M),ERROR)
        self.assertEqual(formula(0,Q,Q,M+1),ERROR)
        self.assertEqual(packet(.5/Q,.5,1)[0],0)
        self.assertEqual(packet(1.5/Q,.5,1)[0],2)
        self.assertEqual(upward(-7,3),-2)
        self.assertEqual(upward(LIMIT*M,LIMIT),M)
        self.assertEqual(upward(-LIMIT*M,LIMIT),-M)

    def test_stale_and_capacity(self):
        book = Window(formula)
        x = np.array([[1.,1.,0.]])
        y = np.array([1])
        for i in range(5):
            book.issue(i,x)
        self.assertEqual(book.outstanding(),4)
        self.assertEqual(book.slots.nbytes,SLOT.itemsize*WIDTH)
        snap = state(book)
        for key,label in ((0,y),(5,y),(1,np.zeros(2)),(1,np.array([2])),(True,y)):
            with self.assertRaises(ValueError):
                book.acknowledge(key,label)
            self.assertEqual(state(book),snap)
        for key,v in ((1,x),(6,x),(5,np.tile(x,(LIMIT+1,1))),(5,np.zeros((0,3)))):
            with self.assertRaises(ValueError):
                book.issue(key,v)
            self.assertEqual(state(book),snap)
        book.acknowledge(1,y)
        snap = state(book)
        with self.assertRaises(ValueError):
            book.acknowledge(1,y)
        self.assertEqual(state(book),snap)
        book.close()
        self.assertFalse(book.outstanding())
        self.assertFalse(book.slots.tobytes().strip(bytes([0])))
        with self.assertRaises(ValueError):
            book.issue(5,x)
        new = Window(formula)
        new.next = MAX_KEY+1
        with self.assertRaises(ValueError):
            new.issue(MAX_KEY+1,x)

    def test_limits(self):
        x = np.tile(np.array([1.,1.,0.]),(LIMIT,1))
        s = Window(formula,M)
        s.issue(0,x)
        record = s.acknowledge(0,np.ones(LIMIT))
        self.assertEqual(s.balance,M)
        self.assertGreater(record["forfeit"],0)
        z = Window(formula,0)
        answer,_ = z.issue(0,x)
        np.testing.assert_array_equal(answer,x[:,-1])
        z.acknowledge(0,np.ones(LIMIT))
        self.assertEqual(z.balance,0)

    def test_schedules(self):
        rng = np.random.default_rng(2412913)
        ids = np.repeat(np.arange(14),rng.integers(1,32,14))
        x = rng.random((len(ids),3))
        y = rng.integers(0,2,len(ids))
        for order,mode in product(("forward","reverse"),MODES):
            r,_ = evaluate(formula,x,y,ids,order,mode)
            self.assertLessEqual(r["peak"],4)
            self.assertEqual(r["retired"]+r["received"],14)
            self.assertLessEqual(r["max_prefix"],.02)
