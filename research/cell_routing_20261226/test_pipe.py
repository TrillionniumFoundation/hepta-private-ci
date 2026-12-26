import io
import unittest

import numpy as np

from compact import moments
from pipe_host import Host, outcome, tool
from pipe_model import ANSWER, REQUEST, Learner, Op, serve


class Local:
    count = staticmethod(moments)

    @staticmethod
    def infer(w,x):
        return int((x@w).argmax())

    def __init__(self):
        x = np.ones((2,65),np.uint8)
        self.model = Learner(moments(x,np.array([0,1]),2),self)
        self.payloads = []

    def send(self,op,key=0,index=0,body=b""):
        self.payloads.append((op,body))
        ack = self.model.apply(op,key,index,body)
        return ANSWER.unpack(ack)[1:]


class PipeProtocol(unittest.TestCase):
    def setUp(self):
        self.ch = Local()
        self.a = self.ch.model
        self.h = Host("airline",self.ch)
        self.origin = self.a.live.digest
        self.x = np.zeros(64,np.uint8)

    def test_interleaving(self):
        for key in (1,2,3):
            self.h.start(key,may_predict=True)
        for key in (1,2):
            self.h.before(key,self.x)
            self.h.observed(key,method="tools/call",name="book_reservation")
        self.h.finish(1,success=None,granted=True)
        self.assertEqual(self.a.live.digest,self.origin)
        with self.assertRaises(ValueError):
            self.h.before(1,self.x)
        self.h.finish(1,success=True,granted=True)
        self.assertNotEqual(self.a.live.digest,self.origin)
        self.assertEqual(self.h.before(2,self.x),0)
        self.h.start(4,may_predict=True)
        self.assertEqual(self.h.before(4,self.x),1)
        self.h.forget(1)
        self.assertFalse(self.h.pending)
        self.assertFalse(self.a.opened)
        self.assertEqual(self.a.live.digest,self.origin)
        for k in (1,2,3,4):
            with self.assertRaises(ValueError):
                self.h.start(k,may_predict=True)
        with self.assertRaises(ValueError):
            self.h.forget(1)

    def test_no_labels(self):
        for i,(value,grant,censored) in enumerate(((None,True,True),(False,True,False),
                                                     (True,False,False)),1):
            self.h.start(i,may_predict=True)
            self.h.before(i,self.x)
            self.h.observed(i)
            self.h.finish(i,success=value,granted=grant,censored=censored)
        self.assertEqual(self.a.live.digest,self.origin)
        self.assertEqual(self.h.label_bytes,0)
        self.assertFalse(any(v for k,v in self.ch.payloads if k!=Op.PREFIX))
        self.assertFalse(self.a.accepted)
        self.h.start(4,may_predict=True)
        self.h.before(4,self.x)
        self.h.cancel(4)
        self.assertNotIn(4,self.a.opened)

    def test_sequence(self):
        self.h.start(1,may_predict=True)
        for op,k,idx,data in [(Op.PREFIX,1,1,bytes(8)),(Op.PREFIX,1,0,bytes(9)),
                              (Op.LEARN,1,0,b""),(Op.LEARN,1,1,b"\0"),
                              (Op.EXIT,0,0,b""),(Op.INSPECT,0,0,b"x")]:
            with self.assertRaises(ValueError):
                self.ch.send(op,k,idx,data)
        self.h.before(1,self.x)
        for raw in (b"",b"\x02",b"\0\1"):
            with self.assertRaises(ValueError):
                self.ch.send(Op.LEARN,1,1,raw)
        with self.assertRaises(ValueError):
            self.h.before(1,self.x)
        self.assertEqual(self.a.live.digest,self.origin)

    def test_projection(self):
        for wrong in [None,False,1,"yes"]:
            with self.assertRaises(ValueError):
                self.h.start(12,may_predict=wrong)
        for args in [("tools/call","reply"),("tools/list","book_reservation"),
                     ("tools/call","unknown"),("tools/call",{})]:
            with self.assertRaises(ValueError):
                tool("airline",*args)
        for x in [(None,1,True),(True,True,True),(1,True,False)]:
            with self.assertRaises(ValueError):
                outcome(*x)

    def test_short(self):
        for raw in (b"",b"abc",REQUEST.pack(Op.OPEN,4,0,5)+b"x",REQUEST.pack(Op.OPEN,4,0,1025)):
            with self.assertRaises(ValueError):
                serve(self.a,io.BytesIO(raw),io.BytesIO())

    def test_limit(self):
        for k in range(64):
            self.h.start(k+1,may_predict=True)
        with self.assertRaises(ValueError):
            self.h.start(65,may_predict=True)
