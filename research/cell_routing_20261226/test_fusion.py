import unittest

import numpy as np

from fusion import (members,plurality,simulate,transmit,winner,schedule,recurrent,grant)
from fusion_stage import collapse,compute
from method_data import Encoder,join,relation,NONE,WIDTH
from method_model import score
from test_method_model import example


class Fusion(unittest.TestCase):
    def test_transport(self):
        rng = np.random.default_rng(52842)
        cuts = np.array([3,100000,1<<25])
        for k in range(1,7):
            for width in (1,13,30,31,35):
                z = rng.integers(-(1<<width),1<<width,(k,100,38),dtype=np.int64)
                x = transmit(z,cuts,rng.integers(2,size=100,dtype=np.int32).astype(bool))
                self.assertLessEqual(x["first"]+x["second"],x["tagged32"])
                if width>32:
                    self.assertGreater(x["escapes"],0)
        edge = np.array([[[0,65536],[0,65535],[0,2**32-1],[0,2**32]]],np.int64)
        v = transmit(edge,cuts,np.ones(4,bool))
        self.assertEqual(v["escapes"],1)
        self.assertEqual(v["rank_uncertain"],1)
        self.assertEqual(v["extra_gap"],1)

    def test_state_table(self):
        catalog = example()
        rng = np.random.default_rng(52843)
        docs = [(("room",),(),(),()),(("taxi",),(),(),()),(("hotel",),(),(),())]*4
        raw = Encoder(catalog).encode(docs)
        w = rng.integers(-100,101,85,dtype=np.int64)
        p = [rng.normal(size=WIDTH),rng.normal(size=(WIDTH,16)),rng.normal(size=16)]
        gate = np.ones(len(docs),bool)
        forward = np.array([2,0,3,1])
        inverse = np.argsort(forward)
        t = compute(catalog,raw,gate,forward,w,p)
        for prior in [NONE,0,1,2,3]:
            z = t.gather(np.arange(len(raw)),np.full(len(raw),prior))
            q = join(raw,relation(catalog),np.full(len(raw),NONE if prior==NONE else inverse[prior]))
            np.testing.assert_array_equal(z,score(q,p)[:,inverse])

    def test_order_and_scope(self):
        catalog = example()
        rng = np.random.default_rng(52844)
        docs = [(("room",),(),(),()),(("taxi",),(),(),()),(("hotel",),(),(),())]*24
        raw = Encoder(catalog).encode(docs)
        w = rng.integers(-2**25,2**25,85,dtype=np.int64)
        p = [rng.normal(size=WIDTH)/10]
        gate = rng.integers(0,2,len(docs)).astype(bool)
        groups = np.repeat(np.arange(8),9)
        depth = np.tile(np.arange(9),8)
        c = schedule(groups,depth,catalog,gate)
        table = compute(catalog,raw,gate,np.arange(4),w,p)
        a,h,_ = simulate([table],c,[1,20,30],65535)
        b,g,x = simulate([table]*6,c,[1,20,30],65535,True)
        np.testing.assert_array_equal(a["limited"],a["vote"])
        np.testing.assert_array_equal(h,g)
        for k in a:
            np.testing.assert_array_equal(a[k],b[k])
        self.assertLessEqual(3*h.sum(),c.repeated.sum())
        self.assertEqual(x["history"],int(h.sum())*6)

    def test_members(self):
        self.assertEqual(members(21),[0,2,4])
        for m in (0,64,True):
            with self.assertRaises(ValueError):
                members(m)
