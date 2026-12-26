from collections import Counter
from fractions import Fraction as F
from unittest import TestCase

import numpy as np

from ..teacher_transfer.streams import visible
from .states import BODY,MODES,REGIMES,decode,probabilities,reference,states,unpack
from .study import certificate,grouped
from .wire import exchange,local


def sample():
    data = []
    for i in range(8):
        rng = np.random.default_rng(500+i)
        x = rng.integers(0,2,(128,320)).astype("<f4")
        y = rng.integers(0,2,128).astype("<f4")
        ids = i+8*(np.arange(len(x))//32)
        data.append((x,y,ids))
    return data


class Cross(TestCase):
    def test_visibility(self):
        def record(hidden,immediate,future):
            actions = [dict(name="talk",arguments=hidden)]
            messages = [dict(role="user",content="first"),dict(role="assistant",tool_calls=actions),
                        dict(role="tool",requestor="assistant",content=hidden),dict(role="assistant",content="ok"),
                        dict(role="user",content="visible"),dict(role="assistant",tool_calls=immediate),
                        dict(role="user",content=future)]
            events,_ = visible(dict(messages=messages),Counter())
            return np.stack([v for v,y in events]),[y for v,y in events]
        a,y = record("a",[],"later")
        b,q = record("b",[dict(name="other")],"different")
        self.assertNotEqual(y,q)
        self.assertTrue(np.array_equal(a,b))
        for code in MODES:
            self.assertTrue(np.array_equal(states(a,code),states(b,code)))
        self.assertEqual(states(a,"first").tolist(),[1,0])
        self.assertEqual(states(a,"previous").tolist(),[0,1])

    def test_layout(self):
        for i in range(8):
            block = reference(bytes([i//2])*128,bytes([i%2])*128)
            self.assertEqual(BODY.unpack(block)[i],128)
        with self.assertRaises(ValueError):
            reference(bytes(129),bytes(129))
        for raw in (bytes(7),bytes(9),bytes(8)):
            with self.assertRaises(ValueError):
                decode(raw,"task",1)
        with self.assertRaises(ValueError):
            decode(bytes([129])+bytes(7),"event",129)
        with self.assertRaises(ValueError):
            unpack(bytes(9))
        x,y,ids = sample()[0]
        with self.assertRaises(ValueError):
            local(x,y,np.zeros(128),"first","task",reference)

    def test_empty(self):
        x = [F(1),F(3)]+[F(0)]*6
        for shrink in (0,1):
            p,r = probabilities(x,shrink)
            self.assertEqual(p,[F(3,4)]*4)

    def test_all_bits(self):
        blocks = sample()
        x,y,idx = blocks[0]
        for code in MODES:
            bits = states(x,code)
            self.assertEqual(set(bits),set(range(4)))
            for r in REGIMES:
                for h in (0,1):
                    (m,q,p,b),_ = exchange(blocks,code,r,h,reference)
                    self.assertEqual(sum(m["ledger"].values()),539)
                    self.assertEqual(m["absent"],[False]*4)
                    result = certificate(grouped(bits,y,idx),q,p,b)
                    self.assertLessEqual(abs(result["delta"]),result["bound"])

    def test_minimum(self):
        x,y,ids = sample()[0]
        x[:] = 0.
        y[:] = 0.
        x[-1,2] = 1.
        y[-1] = 1.
        truth,n,raw,*_ = local(x,y,ids,"previous","task",reference)
        self.assertEqual(truth[5],F(1,32))
        self.assertEqual(n,4)
        self.assertEqual(raw[5],2)
