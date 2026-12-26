from concurrent.futures import ThreadPoolExecutor
from threading import Barrier,Event
from unittest import TestCase
import math

from . import Answers,Rejected,LEARN_ANSWER,SCORE_ANSWER
from .test_memory import A,B,E,F,OK


class ContinuationTests(TestCase):
    def setUp(self):
        self.now=10
        self.h=Answers(clock=lambda:self.now,estimator='continuation')
        self.w=self.h.grant(A,LEARN_ANSWER,approved=True,ttl_seconds=1)
        self.q=self.h.grant(A,SCORE_ANSWER,approved=True,ttl_seconds=3)

    def empty(self):
        self.assertFalse(self.h._tables)
        for table in (self.h._index.counts,self.h._index.totals,self.h._index.widths):
            self.assertFalse(any(table))

    def test_scopes(self):
        with self.assertRaises(Rejected):
            Answers(estimator='both')
        for source,options in [(A,{}),(A,dict(learn=self.q)),(A,dict(score=self.w)),
                               (B,dict(learn=self.w)),(B,dict(score=self.q))]:
            with self.assertRaises(Rejected):
                self.h.observe(source,E,self.fail,**OK,**options)
        first=self.h.observe(A,E,lambda:'首次',learn=self.w,**OK)
        self.assertIsNone(first.bits_per_symbol)
        with self.assertRaises(Rejected):
            self.h.observe(A,E,self.fail,learn=self.w,**OK)
        second=self.h.observe(A,F,lambda:'首次',score=self.q,**OK)
        self.assertLess(second.bits_per_symbol,math.log2(257))
        self.assertEqual(self.h._seen,{E})
        self.h.revoke(self.w)
        self.empty()

    def test_overlap_and_expire(self):
        other=self.h.grant(B,LEARN_ANSWER,approved=True,ttl_seconds=2)
        for i,(owner,grant) in enumerate(((A,self.w),(B,other))):
            r=self.h.observe(owner,bytes([12+i])*32,lambda:'hi',score=None,learn=grant,**OK)
            self.assertEqual(r.version_read+1,r.version_after)
        self.assertEqual(sum(self.h._index.counts[5].values()),6)
        self.assertEqual(sum(self.h._index.counts[4].values()),3)
        self.now+=10**9
        self.h.observe(A,E,lambda:'x',score=self.q,**OK)
        self.assertEqual(sum(self.h._index.counts[5].values()),3)
        self.assertEqual(sum(self.h._index.counts[4].values()),3)
        self.now+=10**9
        last=self.h.observe(A,F,lambda:'hi',score=self.q,**OK)
        self.assertAlmostEqual(last.bits_per_symbol,math.log2(257))
        self.empty()

    def test_abort(self):
        stop=Event()
        def stop_during():
            stop.set()
            return 'x'
        def withdraw():
            self.h.withdraw(A)
            return 'x'
        for load,cancelled in ((stop_during,stop),(withdraw,None)):
            with self.assertRaises(Rejected):
                self.h.observe(A,E,load,learn=self.w,score=self.q,cancelled=cancelled,**OK)
            self.empty()
            self.assertFalse(self.h._seen)

    def test_conflict(self):
        barrier=Barrier(4,timeout=10)
        def load():
            barrier.wait()
            return 'x'
        def submit(i):
            try:
                a=self.h.observe(A,bytes([i+10])*32,load,learn=self.w,score=self.q,**OK)
                self.assertAlmostEqual(a.bits_per_symbol,math.log2(257))
                return 1
            except Rejected:
                return 0
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(submit,range(4))),1)
        self.assertEqual(sum(self.h._index.counts[5].values()),2)
        self.h.withdraw(A)
        self.empty()
