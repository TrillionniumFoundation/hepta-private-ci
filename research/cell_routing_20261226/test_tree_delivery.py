import multiprocessing as mp
import unittest

import numpy as np

from compact import moments
from peer_frames import bind
from test_peer_frames import fixture
from tree_run import exchange


class TestDelivery(unittest.TestCase):
    def setUp(self):
        b = fixture()
        self.spec = bind(b,2,"73"*32)
        self.local = []
        for i in range(2):
            rows = b.subset((b.teacher==0) & (b.group%2==i))
            self.local.append(np.stack([moments(rows.x,rows.y,2)]*3))

    def test_no_subtree(self):
        a,b = mp.Pipe()
        b.close()
        with self.assertRaisesRegex(ValueError,"disconnected"):
            exchange(self.spec,0,[-1,0],{1:a},self.local[0])
        a.close()

    def test_missing_complement(self):
        a,b = mp.Pipe()
        try:
            # Parent echoes the child instead of providing the missing complement.
            b.send_bytes(self.spec.encode(1,2,self.local[1]))
            with self.assertRaisesRegex(ValueError,"identity"):
                exchange(self.spec,1,[-1,0],{0:a},self.local[1])
        finally:
            a.close()
            b.close()

    def test_partial_membership(self):
        a,b = mp.Pipe()
        try:
            b.send_bytes(self.spec.encode(1,1,self.local[0]))
            with self.assertRaisesRegex(ValueError,"identity"):
                exchange(self.spec,0,[-1,0],{1:a},self.local[0])
        finally:
            a.close()
            b.close()


if __name__=="__main__":
    unittest.main()
