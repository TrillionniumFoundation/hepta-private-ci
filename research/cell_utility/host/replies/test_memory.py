from concurrent.futures import ThreadPoolExecutor
import math
from threading import Barrier,Event
from unittest import TestCase
from types import SimpleNamespace as O

from . import Answers,LEARN_ANSWER,SCORE_ANSWER,Rejected
from .memory import LIMIT
from .terminal import visible

A = bytes([1])*32
B = bytes([2])*32
E = bytes([3])*32
F = bytes([4])*32
OK = dict(accepted=True,success=True)


class Observer(TestCase):
    def setUp(self):
        self.time = 1
        self.host = Answers(clock=lambda:self.time)
        self.learn = self.host.grant(A,LEARN_ANSWER,approved=True,ttl_seconds=5)
        self.score = self.host.grant(A,SCORE_ANSWER,approved=True,ttl_seconds=8)

    def test_no_authority(self):
        def fail():
            self.fail("denied loader")
        with self.assertRaises(Rejected):
            self.host.grant(B,LEARN_ANSWER,ttl_seconds=1)
        for kw in ({},dict(learn=self.learn,accepted=True),dict(learn=self.learn,success=True),
                   dict(learn=self.score,**OK),dict(score=self.learn,**OK),dict(learn=object(),**OK)):
            with self.assertRaises(Rejected):
                self.host.observe(A,E,fail,**kw)
        with self.assertRaises(Rejected):
            self.host.observe(B,E,fail,learn=self.learn,**OK)
        with self.assertRaises(Rejected):
            self.host.observe(A,E,fail,learn=self.learn,success=1,accepted=True)

    def test_order_replay_and_removal(self):
        fn = lambda:"Synthetic fixture"
        a = self.host.observe(A,E,fn,score=self.score,learn=self.learn,**OK)
        self.assertAlmostEqual(a.bits_per_symbol,math.log2(257))
        self.assertEqual(a.version_read+1,a.version_after)
        b = self.host.observe(A,F,fn,score=self.score,**OK)
        self.assertLess(b.bits_per_symbol,a.bits_per_symbol)
        self.assertEqual(b.version_read,b.version_after)
        with self.assertRaises(Rejected):
            self.host.observe(A,E,self.fail,learn=self.learn,**OK)
        self.host.revoke(self.learn)
        self.assertFalse(self.host._tables)
        c = self.host.observe(A,F,fn,score=self.score,**OK)
        self.assertEqual(c.bits_per_symbol,a.bits_per_symbol)
        other = self.host.grant(B,LEARN_ANSWER,approved=True,ttl_seconds=1)
        with self.assertRaises(Rejected):
            self.host.observe(B,E,self.fail,learn=other,**OK)

    def test_expiry(self):
        self.host.observe(A,E,lambda:"first",learn=self.learn,**OK)
        def load():
            self.time = 5_000_000_001
            return "expired"
        with self.assertRaises(Rejected):
            self.host.observe(A,F,load,score=self.score,learn=self.learn,**OK)
        self.assertFalse(self.host._tables)
        self.assertEqual(self.host._seen,{E})
        self.time = 1
        with self.assertRaises(Rejected):
            self.host.observe(A,F,self.fail,score=self.score,**OK)

    def test_withdraw_in_flight(self):
        def load():
            self.assertEqual(self.host.withdraw(A),2)
            return "removed"
        with self.assertRaises(Rejected):
            self.host.observe(A,E,load,learn=self.learn,**OK)
        self.assertFalse(self.host._tables)

    def test_cancel_and_text(self):
        cancel = Event()
        def load():
            cancel.set()
            return "stop"
        for text in ("",b"bad","z"*(LIMIT+1),"双"*LIMIT,"\udfff"):
            with self.assertRaises(Rejected):
                self.host.observe(A,E,lambda:text,learn=self.learn,**OK)
        for read in (load,self.fail):
            with self.assertRaises(Rejected):
                self.host.observe(A,E,read,learn=self.learn,cancelled=cancel,**OK)
        self.assertFalse(self.host._seen)

    def test_race(self):
        barrier = Barrier(4,timeout=5)
        def load():
            barrier.wait()
            return "same"
        def write(i):
            try:
                self.host.observe(A,bytes([10+i])*32,load,learn=self.learn,**OK)
                return 1
            except Rejected:
                return 0
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(write,range(4))),1)
        self.assertEqual(self.host._tables[A][0][511],5)
        self.assertEqual(len(self.host._seen),1)

    def test_terminal_shape(self):
        agent = object()
        raw = O(id="f",type="message",status="completed",role="assistant",
                content=[O(type="output_text",annotations=[],text="ok")])
        item = O(type="message_output_item",agent=agent,raw_item=raw)
        result = O(last_agent=agent,is_complete=True,interruptions=[],new_items=[item],
                   raw_responses=[O(output=[raw])],final_output="ok")
        self.assertEqual(visible(result,agent),"ok")
        for name,bad in (("last_agent",object()),("final_output","different"),
                         ("is_complete",False),("interruptions",[1]),("new_items",[item,item])):
            with self.assertRaises(Rejected):
                visible(O(**(vars(result)|{name:bad})),agent)
        raw.content[0].type = "refusal"
        with self.assertRaises(Rejected):
            visible(result,agent)
