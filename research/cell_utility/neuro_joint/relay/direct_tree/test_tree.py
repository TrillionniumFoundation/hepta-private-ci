from unittest import TestCase

import numpy as np

from ..direct_history.wire import stats
from ..direct_lexical.wire import encode
from ..direct_process.test_process import sample
from ..direct_schur.exact import REPLY,aggregate,decode
from . import codec as c
from .network import INDEX,NOTICE,ORDERS,amounts,next_order,notice
from .replay import ARMS,Board,Prefix,first_miss,replay


class Trees(TestCase):
    def test_counts(self):
        x = np.repeat([[0]*17,[1]*17],768,axis=0)
        x[:,0] = 1
        h = 3*stats(x[::3],x[::3,1])
        blob = c.pack_counts(h)
        self.assertEqual(len(blob),194)
        self.assertEqual(c.unpack_counts(1536,blob).tobytes(),h.tobytes())
        for raw in (blob+b"a",blob[:-1],blob[:-1]+b"\xff"):
            with self.assertRaises(ValueError):
                c.unpack_counts(1536,raw)

    def test_lexical(self):
        data = []
        for e in (127,-149,-4):
            v = np.ldexp(np.array([-7.,0.,4.,7.]*64),e)
            packet = encode(v,4)
            state = stats(np.ones((512,17)),np.ones(512))
            data.append(c.owner(state,400,packet))
        value = c.pool([c.read_owner(*h) for h in data])
        self.assertEqual(value.lexical[0],-7*((1<<276)+1+(1<<145)))
        for op,raw in ((c.BUNDLE,c.bundle(data)),(c.SUM,c.combine(value))):
            decoded = c.receive_group(op,raw,3)
            self.assertEqual(decoded.state.tobytes(),value.state.tobytes())
            self.assertEqual(decoded.lexical,value.lexical)
            self.assertEqual(decoded.prices,value.prices)
            for bad in (raw[:-1],raw+b"x"):
                with self.assertRaises(ValueError):
                    c.receive_group(op,bad,3)

    def test_terms(self):
        for scales in ((-149,127),(-27,-27,-27),(-4,0,7)):
            rows = [REPLY.pack(e,*[127*x]*17,1.,0.) for e,x in zip(scales,(-1,1,0))]
            expected = tuple(aggregate(list(g)) for g in zip(*(decode(r) for r in rows),strict=True))
            for op,raw in ((c.TERMS,b"".join(rows)),(c.MERGED,c.reply(rows))):
                self.assertEqual(c.receive_reply(op,raw,len(rows)),expected)
                for bad in (raw[:-1],raw+b"x"):
                    with self.assertRaises(ValueError):
                        c.receive_reply(op,bad,len(rows))
        for integers in ([0]*32,[-1,0,-1],[1,-1],[1<<283,-3]):
            self.assertEqual(c.integers(c.integer_bits(integers),len(integers)),(integers,b""))

    def test_roles(self):
        self.assertEqual(len(INDEX),5040)
        self.assertEqual(next_order(ORDERS[0],[5,5,4,3,2,1,0],"long",1),(0,1,2,6,5,4,3))
        self.assertEqual(next_order(ORDERS[0],[5]*7,"short",1),ORDERS[0])
        self.assertEqual(next_order(ORDERS[5],[5]*7,"long",4),ORDERS[5])
        with self.assertRaises(ValueError):
            notice(NOTICE.pack(5039),ORDERS[0])
        self.assertEqual(first_miss([10,9,100],[10,10,1]),[2,-1])
        self.assertEqual(first_miss([10,10],[10,10]),[0,0])

    def test_all_arms(self):
        history = [[] for _ in range(8)]
        boards = [Board(Prefix(t,w,history),3,None,None) for t,w in enumerate(sample(),1)]
        result,timing = replay(boards)
        self.assertEqual(set(result["routes"]),set(ARMS))
        self.assertEqual(set(timing),set(ARMS))
        for key,v in result["routes"].items():
            for w in v["waves"]:
                costs = amounts(w["edges"],3)
                expected = 5 if key in ("plain","star") else 10
                self.assertEqual(costs["hops"],expected)
                if expected==5:
                    self.assertLessEqual(costs["critical"],621)
                elif ARMS[key][2]:
                    self.assertGreaterEqual(costs["critical"],792)
