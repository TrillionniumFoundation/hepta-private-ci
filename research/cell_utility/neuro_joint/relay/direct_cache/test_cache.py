from unittest import TestCase
from unittest.mock import patch

import numpy as np

from ..direct_bitpack.codec import send
from ..direct_bitstar.reference import Board,route
from ..direct_history.wire import ACK,stats
from ..direct_lexical.wire import EXP,encode
from ..direct_process.test_process import sample
from ..direct_schur.project import DIRECTION
from ..direct_shards.wire import frame
from ..transport.frames import HEADER
from .codec import pack,unpack
from .replay import acknowledge,replay
from .wire import (DELTA,DOWN,UP,Prior,Record,choose,exchange,receive,repair,request,respond,source)


RANDOM = encode(np.random.default_rng(9127).normal(size=256),4)


def fixture(direction,seq=2):
    if direction==UP:
        state = stats(np.ones((8,17)),np.zeros(8))
        from ..direct_bitpack.codec import reference
        blob = send("python",1,seq,state,400,RANDOM,{"python":reference})
    else:
        blob = frame(DIRECTION,1,1,RANDOM,bits=4,seq=seq)
    return source(blob,direction,1,seq)


class Protocol(TestCase):
    def test_roundtrip(self):
        rng = np.random.default_rng(9112)
        examples = [RANDOM,encode(np.zeros(256),4),
                    EXP.pack(*([-149,127]*4))+bytes([0x97])*128,
                    EXP.pack(*([127,-149]*4))+bytes([0x79])*128]
        examples.extend(encode(rng.normal(size=256),4) for _ in range(10))
        for current in examples:
            for base in [None,*examples]:
                data = pack(current,base)
                self.assertEqual(unpack(data,base),current)
                self.assertLessEqual(len(data),142 if base is None else 175)
                for bad in (b"",data[:-1],data+b"\0"):
                    with self.assertRaises(ValueError):
                        unpack(bad,base)
        with self.assertRaises(ValueError):
            pack(EXP.pack(*([0]*8))+bytes([0x88])*128)

    def test_recover(self):
        previous = Prior(1,RANDOM)
        for direction in (UP,DOWN):
            item = fixture(direction)
            current,info = exchange(item,"one",previous,previous,Record())
            self.assertEqual(current,item.original())
            self.assertEqual(info[1:],[1,0,0])
            for rx in (None,Prior(0,RANDOM),Prior(2,RANDOM)):
                record = Record()
                current,cost = exchange(item,"one",previous,rx,record)
                self.assertEqual(current,item.original())
                self.assertEqual(cost[1:],[1,21,20+len(pack(RANDOM))])
                self.assertEqual((record.attempts,record.failures),(1,1))
            _,cost = exchange(item,"one",Prior(0,RANDOM),None,Record())
            self.assertEqual(cost[1:],[0,0,0])
            _,cost = exchange(item,"adaptive",previous,None,Record(3,3))
            self.assertEqual(cost[1:],[0,0,0])
            with patch(__package__+".wire.respond",return_value=b""):
                with self.assertRaises(ValueError):
                    exchange(item,"one",previous,None,Record())

    def test_reject(self):
        item = fixture(DOWN)
        delta,absolute = choose(item,"one",Prior(1,RANDOM),Record())
        self.assertEqual(HEADER.unpack_from(delta)[3],DELTA[DOWN])
        for bad in (delta[:-1],delta+b"x",delta[:20]+b"\x00"+delta[21:],
                    frame(DELTA[DOWN],1,1,b"\x01\x00",bits=4,seq=2)):
            with self.assertRaises(ValueError):
                receive(bad,DOWN,1,2,None)
        with self.assertRaises(ValueError):
            respond(item,absolute,request(1,3))
        replacement = respond(item,absolute,request(1,2))
        with self.assertRaises(ValueError):
            repair(1,2,replacement[:-1])
        for bad in (b"",frame(ACK,1,1,b"\x02",seq=2)):
            with self.assertRaises(ValueError):
                acknowledge(bad,1,2,3)

    def test_route(self):
        history = [[] for _ in range(8)]
        boards = [Board(t,w,history,None,None) for t,w in enumerate(sample(),1)]
        for mode in ("fixed","price"):
            expected,record = route(boards,0,mode,None)
            materials = []
            for seq,(board,head) in enumerate(zip(boards,expected,strict=True),1):
                plan = board.candidates[head.root]
                stages = [[source(item[d],d,i,seq) for i,item in enumerate(plan.links,1)] for d in (UP,DOWN)]
                materials.append((stages,[link[2] for link in plan.links],plan.final))
            data,fees,_ = replay(materials,expected,"normal","one")
            self.assertTrue(all(f<=r[3] for f,r in zip(fees,record["ledger"],strict=True)))
            self.assertEqual(sum(row[UP][1] for row in data),21 if mode=="fixed" else 0)
            self.assertEqual(sum(row[DOWN][1] for row in data),21)
