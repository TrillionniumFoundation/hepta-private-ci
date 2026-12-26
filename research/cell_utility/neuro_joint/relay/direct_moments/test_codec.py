from unittest import TestCase

import numpy as np

from transfer_domain.freeze import features
from ..direct_history.wire import stats
from ..direct_lexical.wire import encode,restore
from ..direct_stream.test_stream import synthetic
from ..transport.frames import HEADER
from .codec import (BASE,LIMIT,METHODS,PAIR,SCHEMA,TAIL,TRIANGLE,radix,receive,send)
from .replay import costs,panel,schedule


def binary(data):
    return stats(np.c_[np.ones(len(data)),data[:,:16]],data[:,16])


SIGNAL = encode(np.linspace(-1,1,256),4)


class Moments(TestCase):
    def exercise(self,table):
        state = binary(table)
        packets = {}
        for mode in METHODS:
            blob = send(mode,7,3,state,BASE,SIGNAL)
            packets[mode] = blob
            c,h,g = receive(blob,7,3)
            self.assertEqual(c,BASE)
            self.assertEqual(state.tobytes(),h.tobytes())
            self.assertEqual(restore(SIGNAL,4).tobytes(),g.tobytes())
            self.assertLessEqual(len(blob),508 if mode=="legacy" else BASE+TAIL+LIMIT)
        self.assertEqual(packets["best"],min(list(packets.values())[:-1],key=len))
        return packets

    def test_edges(self):
        self.assertEqual(LIMIT,((513**17*257**136-1).bit_length()+7)//8)
        rng = np.random.default_rng(4412)
        for n in (1,2,9,32,257,511,512):
            self.exercise(np.ones((n,17)))
            x = self.exercise(np.zeros((n,17)))
            self.assertEqual(len(x["pair"]),BASE+TAIL+1)
            for _ in range(4):
                self.exercise(rng.integers(0,2,(n,17)))

    def test_schema(self):
        cases = [[],[""],["use"],["use","use"],["","lookup","use"],[""]*9,["use"]*9]
        legal = [list(features(role,actions,1,1,0,parallel)[:16])+[t%2]
                 for t,actions in enumerate(cases) for role in ("user","tool")
                 for parallel in ([False,True] if actions and actions[-1] else [False])]
        x = self.exercise(np.array(legal))
        self.assertEqual(HEADER.unpack_from(x["schema"])[3],SCHEMA)
        broken = np.array(legal)
        broken[0,1] = 0  # break complement of has-actions
        x = self.exercise(broken)
        self.assertEqual(x["triangle"],x["schema"])
        self.assertEqual(HEADER.unpack_from(x["schema"])[3],TRIANGLE)

    def test_reject(self):
        state = binary(np.zeros((1,17)))
        for raw in (b"",b"\0\0",b"\x01\0",b"\xff"*3,b"\xff"*(LIMIT+1)):
            with self.assertRaises(ValueError):
                radix(1,PAIR,raw=raw)
        for n in (0,513):
            with self.assertRaises(ValueError):
                radix(n,PAIR,raw=b"\0")
        for mode in METHODS:
            z = send(mode,1,2,state,2**32-1,SIGNAL)
            for packet,node,seq in ((z[1:],1,2),(z[:-1],1,2),(z+b"a",1,2),(z,2,2),(z,1,3)):
                with self.assertRaises(ValueError):
                    receive(packet,node,seq)
        state[17] = 1
        with self.assertRaises(ValueError):
            radix(1,PAIR,state=state)
        state[17] = 0
        state[18] = 1
        with self.assertRaises(ValueError):
            radix(1,TRIANGLE,state=state)

    def test_schedules(self):
        row = [[3,3]]*7+[[4,4]]
        self.assertEqual(schedule([row,row])[:-1],[[0,0]]*8)
        self.assertEqual(schedule([row,row])[-1],[1,-1])
        self.assertEqual(schedule([[[1,2]]*8,[[1000,1]]*8]),[[1,-1]]*9)
        self.assertEqual(costs([200]*8,[200]*8,True)[0],[1400,1400+1925+63,0])
        self.assertEqual(costs([200]*8,[199]*8,True)[0],[1393,1400+1925+63+7*45,7])

    def test_socket(self):
        data,timer = panel(synthetic()[:1])
        self.assertEqual(len(timer),1)
        for kind in ("fresh","prefix"):
            self.assertEqual(data["waves"][0]["frames"]["fresh"],data["waves"][0]["frames"]["prefix"])
            self.assertEqual(len(timer[0]["samples"][kind]),8)
