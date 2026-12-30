import unittest
import numpy as np
from . import sparse_field as s

class TestScope(unittest.TestCase):
    def test_orthogonal(self):
        x=s.af.codes()
        for i in (0,1):
            a=s.code(i)
            self.assertLess(abs(a@x.T).max(),1e-13)
            self.assertLess(abs(a@s.code(1-i).T).max(),1e-13)
            gate=46*(a@a.T)-40.25
            self.assertGreater(np.diag(gate).min(),5.749)
            self.assertLess(np.max(gate-48*np.eye(256)),-5.749)
    def test_overlap(self):
        t=s.adj([(0,1),(0,2),(1,3)])
        self.assertEqual(int(t.sum()),6)
        self.assertFalse(t[1,2])
        for bad in [[(-1,2)],[(0,0)],[(1,256)],[(True,2)],[(1,2),(1,2)],[(2,1)]]:
            with self.assertRaises(ValueError):
                s.adj(bad)
        for i in [-1,2,True,1.]:
            with self.assertRaises(ValueError):
                s.code(i)
            with self.assertRaises(ValueError):
                s.sites(i)
    def test_sites(self):
        for index,old in enumerate((s.af.SRC,s.af.DEST)):
            arr=np.zeros(1024,int)
            for block in (old,s.sites(0)[index],s.sites(1)[index],slice(0,7) if not index else slice(-7,None)):
                arr[block]+=1
            self.assertEqual(arr.max(),1)
            self.assertEqual(arr.sum(),775)
    def test_stale(self):
        class Fake:
            table=np.zeros((256,256),dtype="<f4")
            unit=np.float32(13.)
            def digest(self): return s.sha256(self.table).hexdigest()
            def bank(self,i): return self.table
        f=Fake()
        parent=f.digest()
        a=s.Coupled.install(f,0,[(0,1)],parent)
        with self.assertRaisesRegex(ValueError,"stale"):
            s.Coupled.install(f,0,[],parent)
        self.assertEqual(f.digest(),a["full_sha256"])
        self.assertEqual(s.Coupled.install(f,0,[],f.digest())["full_sha256"],parent)
    def test_all_subsets(self):
        m=s.code(0)@s.code(0).T
        r=s.af.response(s.af.GAIN*m)
        q=s.r.sigmoid(46*m-40.25)*(r-.375)/(r[0,0]-.375)
        # Simultaneous error bound for every subset of incoming addresses.
        self.assertLess(abs(q-np.eye(256)).sum(axis=1).max(),.05)
