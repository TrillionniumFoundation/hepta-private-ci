"""Positive synthetic tests. No supplied model, dataset or host operations."""
from pathlib import Path
import math
import runpy
import struct
import unittest

ROOT=Path(__file__).resolve().parent
p=runpy.run_path(str(ROOT/'probe.py'))


class DirectTests(unittest.TestCase):
    def test_band_and_covariance_order(self):
        frequencies=(1,2,4,8,16,32,62,1,1)
        weights=(1.,1.,1.,1.,1.,1.,1.,.25,-.5)
        x=[w*math.cos(math.tau*k*i/125) for i in range(125) for w,k in zip(weights,frequencies)]
        f=p['describe'](x)
        self.assertEqual(len(f),144)
        for axis,band in enumerate((0,1,2,3,4,5,5,0,0)):
            for j in range(6):
                target=abs(weights[axis])/math.sqrt(2) if band==j else 0
                self.assertAlmostEqual(f[54+j*9+axis],target,places=12)
        self.assertAlmostEqual(f[108+6],.125)
        self.assertAlmostEqual(f[108+7],-.25)
        self.assertAlmostEqual(f[-1],-.0625)

    def test_transform_clip_and_last_affine_row(self):
        mean=[float(i) for i in range(9)]
        model=struct.pack('<18d2755f',*mean,*([2.]*9),*([0.]*(143*19)),*range(19),*range(19))
        x=[mean[j]+(12 if j==0 else 0 if j<7 else 5*(-1)**t) for t in range(125)for j in range(9)]
        raw=struct.pack('<1125f',*x)
        norm,feat,scores=p['predict'](p['decode'](model),raw)
        self.assertEqual(struct.unpack_from('<f',norm)[0],1)
        cov=.25-(.5/125)**2
        self.assertAlmostEqual(struct.unpack('<144d',feat)[-1],cov)
        for i,v in enumerate(struct.unpack('<19d',scores)):
            self.assertAlmostEqual(v,i*(1+cov))

    def test_independent_fft(self):
        import numpy as np
        design=runpy.run_path(str(ROOT/'export.py'))['design']
        z=np.sin(np.arange(1125,dtype=np.float64)**1.15+.77).astype('<f4').reshape(1,125,9)
        f=p['describe'](z.ravel().tolist())
        self.assertLess(float(np.max(np.abs(design(z)-f))),1e-12)


if __name__=='__main__':
    unittest.main()
