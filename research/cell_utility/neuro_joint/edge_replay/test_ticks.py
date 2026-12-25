"""Exact discrete replay and checks for stale propagation and tie boundaries."""
import unittest
import numpy as np
from ..adaptive.compare import recurrence
from . import ticks


class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx=ticks.backend()
        cls.dll=ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__,None,None,None)

    def trial(self,raw,lengths,old,new):
        x=np.ascontiguousarray(raw,dtype=np.uint8)
        lengths=np.asarray(lengths,dtype=np.int32)
        episodes=[dict(features=part.tolist()) for part in np.split(x,np.cumsum(lengths)[:-1])]
        def reference(edges):
            return recurrence(episodes,[int(v) if v!=-1 else None for v in edges],"learned_home")[0]
        a=ticks.heat(self.dll,x,lengths,old)[0]
        b=ticks.heat(self.dll,x,lengths,new)[0]
        c,stats=ticks.heat(self.dll,x,lengths,new,old,a.copy(),"patch")
        z=ticks.heat(self.dll,x,lengths,new,old,a.copy(),"shortcut")[0]
        np.testing.assert_array_equal(b,c)
        np.testing.assert_array_equal(a[:,1],reference(old))
        np.testing.assert_array_equal(b[:,1],reference(new))
        self.assertEqual(stats["changed"],int(np.any(a[:,1]!=b[:,1],axis=1).sum()))
        self.assertLessEqual(stats["changed"],stats["full"])
        self.assertEqual(stats["inspected"]+stats["full"]-stats["triggers"],
                         len(x) if np.any(old!=new) else 0)
        return a,b,z,stats

    def test_interacting_edges(self):
        rng=np.random.default_rng(123)
        for changes in [0,1,4,64]:
            for threshold in (.05,.25,.75):
                x=(rng.random((280,64))<threshold)
                old=(np.arange(64,dtype=np.int32)+5)%64
                new=old.copy()
                new[:changes]=(old[:changes]+1)%64
                new[1:changes:2]=-1
                self.trial(x,[1,71,83,45,80],old,new)

    def test_tie_and_hidden_state(self):
        # First unit competes with twelve other units. Removing its incoming
        # edge admits it on a 13-way tie. The old twelfth unit must leave.
        x=np.zeros((24,64),dtype=np.uint8)
        x[0,40]=1
        x[1,:13]=1
        old=np.full(64,-1,dtype=np.int32)
        old[0]=40
        new=np.full_like(old,-1)
        a,b,z,stats=self.trial(x,[24],old,new)
        self.assertEqual(a[1,1,0],0)
        self.assertGreater(b[1,1,0],0)
        self.assertEqual(b[1,1,12],0)
        self.assertEqual(np.count_nonzero(z[1,1]),13)
        self.assertEqual(stats["triggers"],1)
        self.assertGreater(stats["full"],stats["changed"])
        # A higher-index candidate on the same tie cannot enter.
        old[:]=-1
        old[12]=40
        self.assertEqual(self.trial(x,[24],old,new)[3]["full"],0)

    def test_active_change_can_resynchronize(self):
        x=np.zeros((8,64),dtype=np.uint8)
        x[[0,1],[36,5]]=1
        old=np.full(64,-1,dtype=np.int32)
        old[5]=36
        new=np.full_like(old,-1)
        s=self.trial(x,[8],old,new)[3]
        self.assertEqual((s["full"],s["changed"],s["synchronized"]),(4,3,1))

    def test_no_native_write_on_rejected_shape(self):
        raw=np.zeros((3,64),dtype=np.uint8)
        lengths=np.array([2,1],dtype=np.int32)
        g=np.full(64,-1,dtype=np.int32)
        out=np.zeros((3,4,64),dtype=np.int32)
        args=[raw,raw.size,lengths,2,g,64,g,64,out,out.size,0,np.zeros(6,dtype=np.int32),6]
        for idx,v in [(9,out.size-1),(12,5),(5,63),(7,63),(1,raw.size-1),(3,1),(10,8)]:
            wrong=list(args)
            wrong[idx]=v
            self.assertNotEqual(self.dll.replay(*wrong),0)
        self.assertFalse(out.any())
        for k in (-2,64,20):
            g[20]=k
            with self.assertRaises(ValueError):
                ticks.heat(self.dll,raw,lengths,g)
