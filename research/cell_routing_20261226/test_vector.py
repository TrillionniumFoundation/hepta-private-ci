import io
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from quadratic import D,N,P,RIDGE,explicit
from vector_solver import centered,iterate,prepare
from vector_wire import compile_peer,frame,receive


class Packet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.exe = Path(cls.tmp.name)/"operator"
        compile_peer(cls.exe)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def call(self,x,y,b):
        path = Path(self.tmp.name)/"rows"
        np.column_stack((x,y)).tofile(path)
        return subprocess.run([self.exe,"4",path],input=b,capture_output=True,timeout=4)

    def test_product(self):
        rng = np.random.default_rng(17)
        x = rng.integers(2,size=(39,D),dtype=np.uint8)
        x[:,N] = 1
        x[0,:] = 1
        y = rng.integers(2,size=len(x),dtype=np.uint8)
        z = explicit(x).astype(float)
        v = rng.standard_normal(P)
        r = self.call(x,y,frame(4,1,8*P)+v.tobytes())
        self.assertEqual(r.returncode,0)
        stream = io.BytesIO(r.stdout)
        pair = np.frombuffer(receive(stream,4,0,4*P),"<u2").reshape(2,P)
        self.assertTrue(np.array_equal(pair,np.stack([z.sum(axis=0),z.T@y])))
        prod = np.frombuffer(receive(stream,4,1,8*P),"<f8")
        np.testing.assert_allclose(prod,z.T@(z@v),rtol=1e-10,atol=1e-10)
        self.assertEqual(stream.read(),b"")

    def test_invalid(self):
        x = np.zeros((1,D),np.uint8)
        x[0,N] = 1
        y = np.zeros(1,np.uint8)
        for payload in (b"\0",frame(3,1,8),frame(4,0,8),frame(4,1,16),frame(4,1,8),
                        frame(4,1,8)+np.array([np.inf]).tobytes()):
            self.assertNotEqual(self.call(x,y,payload).returncode,0)
        with self.assertRaises(ValueError):
            receive(io.BytesIO(frame(3,0,8)),3,0,8)
        with self.assertRaises(ValueError):
            receive(io.BytesIO(frame(4,0,8)),3,0,8)
        x[0,N] = 0
        self.assertNotEqual(self.call(x,y,b"").returncode,0)
        x[0,N] = 1
        x[0,4] = 2
        self.assertNotEqual(self.call(x,y,b"").returncode,0)
        x[0,4] = 0
        y[0] = 3
        self.assertNotEqual(self.call(x,y,b"").returncode,0)


class Algebra(unittest.TestCase):
    def test_variance(self):
        x = np.random.default_rng(113).integers(2,size=(93,D),dtype=np.uint8)
        x[:,N] = 1
        x[:,1] = x[:,0]
        x[:,2] = 1-x[:,0]
        x[:,3] = 0
        z = explicit(x).astype(float)
        t,c,v = centered(z.sum(axis=0))
        h = z@t
        np.testing.assert_allclose(h[:,D:].mean(axis=0),0,atol=1e-14)
        np.testing.assert_allclose(h[:,D:].var(axis=0),v,atol=1e-14)
        np.testing.assert_allclose(h[:,:N].T@h[:,:N]/len(x),c,atol=1e-14)
        with self.assertRaises(ValueError):
            prepare(z.sum(axis=0),"unsupported")

    def test_ridge(self):
        x = np.zeros((13,D),np.uint8)
        x[:,N] = 1
        x[:6,0] = 1
        z = explicit(x).astype(float)
        b = z.T@np.arange(len(z)) / 13
        class Model:
            counts = z.sum(axis=0),b
            start_bytes = bytes = 0
            def __call__(self,v):
                return z.T@(z@v)+RIDGE*v
        oracle = Model()
        r = iterate(oracle,"diagonal",{},(1,2,4))[-1]
        self.assertEqual(r["step"],2)
        np.testing.assert_allclose(oracle(r["weights"]),b,atol=1e-11)
