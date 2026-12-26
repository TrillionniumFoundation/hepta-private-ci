from hashlib import sha256
from struct import pack
import unittest

import numpy as np

from host_control import deliver,finish,solve
from host_eval import links,read_loss
from host_peer import frame,stats,unwrap,validation,LENGTHS,SCALE


class HostPeer(unittest.TestCase):
    def test_exact_intersections(self):
        raw = pack("<QBB",5,1,6)+pack("<QBB",2,2,2)
        h = sha256(raw).digest()
        a = stats(raw,2)
        body = np.frombuffer(unwrap(a,0,2,h),"<u2").reshape(2,-1)
        self.assertEqual([int(z.sum()) for z in body],[9,3])
        self.assertEqual(body[0,-65:].nonzero()[0].tolist(),[0,2,64])
        with self.assertRaises(ValueError):
            stats(raw,0)
        with self.assertRaises(ValueError):
            stats(raw[:-1],2)

    def test_faults(self):
        bindings = [bytes(32)]*4
        raw = bytes(LENGTHS[0])
        first = frame(0,0,bindings[0],raw)
        table = {}
        self.assertTrue(deliver(table,0,first,0,bindings))
        self.assertFalse(deliver(table,0,first,0,bindings))
        for rank,msg,stage in [(0,first[:-1]+b"1",0),(1,first,0),(0,first,2),
                               (0,first[:8],0),(4,first,0),
                               (0,frame(0,0,b"a"*32,raw),0)]:
            with self.assertRaises(ValueError):
                deliver(table,rank,msg,stage,bindings)
            self.assertEqual(table,{0:first})
        with self.assertRaises(ValueError):
            finish(table)
        for i in (3,2,1):
            self.assertTrue(deliver(table,i,frame(0,i,bindings[i],raw),0,bindings))
        self.assertEqual(finish(table),[table[i] for i in range(4)])

    def test_feedback(self):
        raw = pack("<QBB",0,3,0)+pack("<QBB",7,1,0)
        bc = frame(1,255,bytes(32),bytes(LENGTHS[1]))
        msg = validation(raw,0,bc)
        h = sha256(sha256(raw).digest()+bc).digest()
        n,loss = read_loss(msg,0,h)
        self.assertEqual(n,[1,0,0,0])
        self.assertEqual(loss,[[SCALE**2]*15]+[[0]*15]*3)
        with self.assertRaises(ValueError):
            read_loss(msg,0,bytes(32))

    def test_policy_ties(self):
        self.assertEqual(links([[0]*15]*4,2),[1,2,4,8])
        loss = [[9]*15 for _ in range(4)]
        loss[0][2] = loss[0][4] = loss[0][6] = 1
        self.assertEqual(links(loss,2),[3,2,4,8])

    def test_nearest(self):
        s = np.zeros((65,65),np.int64)
        s[64,64] = 3
        b = np.zeros(65,np.int64)
        b[64] = 1
        out = solve(s,b)
        self.assertEqual(out.tolist(),[0]*64+[round(SCALE/7)])
