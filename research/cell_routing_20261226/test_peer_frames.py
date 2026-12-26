import multiprocessing as mp
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zlib

import numpy as np

from compact import Batch, D, moments
from peer_frames import bind, HEAD, Replica, Ledger


def fixture():
    n = 48
    x = np.zeros((n,D),np.uint8)
    x[:,[2,-1]] = 1
    teacher = np.repeat(np.arange(3),16)
    groups = np.arange(n) % 16
    return Batch(x,groups % 2,teacher,groups,groups*0,groups*0,2)


def crash(path,spec):
    db = Ledger(path,spec)
    db.withdraw(lambda:os._exit(29))


class TestPeer(unittest.TestCase):
    def setUp(self):
        self.b = fixture()
        self.s = bind(self.b,2,"55"*32)
        self.local = []
        for i in range(2):
            part = self.b.subset((self.b.teacher==0) & (self.b.group%2==i))
            m = moments(part.x,part.y,2)
            self.local.append(np.stack([m]*3))
        self.m = self.local[0] + self.local[1]
        self.f = self.s.encode(1,3,self.m)

    def test_partition(self):
        for nodes in [0,3,5,16]:
            with self.assertRaises(ValueError):
                bind(self.b,nodes,"55"*32)
        self.b.group[0] = self.b.group[1]
        with self.assertRaisesRegex(ValueError,"duplicate sample"):
            bind(self.b,2,"55"*32)

    def test_complete(self):
        peer = Replica(self.s,0,self.local[0])
        with self.assertRaisesRegex(ValueError,"partial"):
            peer.finish()
        with self.assertRaisesRegex(ValueError,"overlap"):
            peer.receive(3,self.f)
        right = self.s.encode(1,2,self.local[1])
        self.assertTrue(peer.receive(2,right))
        self.assertFalse(peer.receive(2,right))
        # A structurally valid different statement about the same participants.
        conflict = self.s.encode(1,2,self.local[0])
        with self.assertRaisesRegex(ValueError,"conflict"):
            peer.receive(2,conflict)
        self.assertEqual(peer.finish(),self.f)

    def test_counts(self):
        for loc in [(0,2,2),(1,2,64),(2,65,2),(1,64,64),(0,0,1)]:
            m = self.m.copy()
            m[loc] -= 1
            with self.assertRaises(ValueError):
                self.s.encode(1,3,m)

    def test_identity(self):
        for epoch,mask in [(1,4),(1,2),(0,3),(2,3),(1,0)]:
            with self.assertRaises(ValueError):
                self.s.decode(self.f,epoch,mask)
        other = bind(self.b,2,"66"*32)
        with self.assertRaises(ValueError):
            other.decode(self.f,1,3)

    def test_framing(self):
        for f in [b"",self.f[:-1],self.f+b"a",self.f+self.f,
                  self.f[:HEAD.size]+zlib.compress(b"0"*20000)]:
            with self.assertRaises(ValueError):
                self.s.decode(f,1,3)

    def test_restart(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp)/"data.db"
            db = Ledger(file,self.s)
            with self.assertRaisesRegex(ValueError,"missing"):
                db.commit(2,self.s.encode(2,3,self.m[:2]))
            self.assertTrue(db.commit(1,self.f))
            self.assertFalse(db.commit(1,self.f))
            db.close()
            p = mp.get_context("spawn").Process(target=crash,args=(file,self.s))
            p.start()
            p.join(10)
            self.assertEqual(p.exitcode,29)
            db = Ledger(file,self.s)
            self.assertEqual(db.read()[0],1)
            altered = self.m.copy()
            altered[0,D:] = 2*self.local[1][0,D:]
            with self.assertRaisesRegex(ValueError,"survivor"):
                db.commit(2,self.s.encode(2,3,altered[:2]))
            with self.assertRaisesRegex(ValueError,"conflicting"):
                db.commit(1,self.s.encode(1,3,altered))
            self.assertTrue(db.withdraw())
            db.close()
            db = Ledger(file,self.s)
            with self.assertRaisesRegex(ValueError,"withdrawn"):
                db.commit(1,self.f)
            self.assertTrue(np.array_equal(db.read()[1],self.m[:2]))
            db.close()


if __name__=="__main__":
    unittest.main()
