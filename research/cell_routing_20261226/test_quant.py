from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from quant_run import bound
from quant_wire import MAGIC,HEADER,SCALE,build,encode,decode,Service
from quadratic import D,N,P,RIDGE,explicit


class Quantized(unittest.TestCase):
    def test_encoded(self):
        for bits in (8,16,64):
            v = np.linspace(-8.,9.,P)
            head,c,q = encode(v,bits)
            out = decode(head+c.tobytes(),bits,P)
            self.assertTrue(np.array_equal(q,out))
            tol = 0 if bits==64 else 4.5/(2**(bits-1)-1)+1e-12
            self.assertLessEqual(abs(q-v).max(),tol)
            self.assertEqual(encode(np.zeros_like(v),bits)[2].sum(),0)
        for packet in (b"",SCALE.pack(0.)+b"\0",SCALE.pack(1.)+b"\x80",
                       SCALE.pack(float("inf"))+b"\0"):
            with self.assertRaises(ValueError):
                decode(packet,8,1)
        with self.assertRaises(ValueError):
            encode(np.full(P,np.nan),8)

    def test_residual(self):
        b = np.zeros(P)
        b[N] = 1
        w = b/(RIDGE+1)
        s = bound(w,b,np.zeros(P))
        self.assertEqual(s["gap_limit"],0)
        self.assertEqual(s["objective"],.4)
        self.assertTrue(s["passes"])
        self.assertFalse(bound(w,b,np.ones(P))["passes"])

    def test_worker(self):
        with TemporaryDirectory() as t:
            path = Path(t)
            exe = path/"operator"
            build(exe)
            rng = np.random.default_rng(84332)
            x = rng.integers(2,size=(111,D),dtype=np.uint8)
            x[:,N] = 1
            x[:,4] = 0
            y = rng.integers(2,size=len(x),dtype=np.uint8)
            v = rng.normal(size=P)
            z = explicit(x).astype(float)
            np.column_stack((x,y)).tofile(path/"sample")
            args = [exe,"0",path/"sample"]
            with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
                op = Service([p],[len(x)])
                np.testing.assert_array_equal(op.counts,np.stack((z.sum(axis=0),z.T@y)))
                for bits,center,tol in [(64,False,1e-12),(16,True,.0002),
                                        (16,False,.0002),(8,True,.05),(8,False,.05)]:
                    q,aq = op.product(v,bits,center)
                    exact = z.T@(z@q)+RIDGE*q
                    self.assertLess(np.linalg.norm(aq-exact)/np.linalg.norm(exact),tol)
                p.stdin.close()
                self.assertEqual(p.wait(timeout=5),0)
            for head in (HEADER.pack(MAGIC+32,0,1,0),HEADER.pack(MAGIC+8,1,1,0),
                         HEADER.pack(MAGIC+8,0,0,0),HEADER.pack(MAGIC+8,0,1,100000)):
                r = subprocess.run(args,input=head,capture_output=True,timeout=5)
                self.assertNotEqual(r.returncode,0)
