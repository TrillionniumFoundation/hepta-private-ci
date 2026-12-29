import os,tempfile,unittest
from pathlib import Path
import numpy as np
from .core import Row
from .pool import solve


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hold=tempfile.TemporaryDirectory()
        cls.native=Row(cls.hold.name)

    @classmethod
    def tearDownClass(cls):
        cls.hold.cleanup()

    def test_limits(self):
        w=np.resize(np.array([-64,64,0,1,-1],float),(155,75))
        w[-1,:]=0
        for s in (40,2):
            centered=(w-w.mean(axis=0))/s
            self.assertTrue(np.array_equal(self.native.restore(centered,s),w[:154]/s))

    def test_reject(self):
        t=np.zeros((155,75))
        for k in (1/155.,1e-6,np.inf,65,-65,2**33):
            t[-2,-1]=k/2
            self.assertRaises(ValueError,self.native.restore,t,2)

    def test_sizing(self):
        y=np.zeros(154,dtype='<i8')
        x=np.zeros(155,dtype='<i8')
        for a,b in ((1241,1232),(1232,1232),(1240,1224)):
            self.assertNotEqual(self.native.fn(x.ctypes.data,a,y.ctypes.data,b),0)
        self.assertEqual(self.native.fn(x.ctypes.data,1240,y.ctypes.data,1232),0)

    def test_row_offsets(self):
        # Adding a constant to every candidate including the anchor does not change the differences.
        a=np.zeros((155,75))
        a[0,0]=.25
        q=self.native.restore(a,40)
        self.assertTrue(np.array_equal(q,self.native.restore(a+3,40)))

    @unittest.skipUnless('PFT_MAIN' in os.environ,'pinned readout code')
    def test_pooled(self):
        a,b,r=solve(Path(os.environ['PFT_MAIN']),self.native)
        self.assertEqual(len(a),2)
        self.assertLess(np.max(abs(a[0]-b[0])),1e-11)
        self.assertGreater(np.max(abs(a[1]-b[1])),2.)
        for res in r['method']:
            self.assertLess(res['reference']['objective'],1e-20)
            self.assertGreater(res['reference']['conflicting_residual'],1.)
