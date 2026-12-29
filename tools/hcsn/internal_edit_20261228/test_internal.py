from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from .infer import levels,ALPHABET
from .weights import restore,dct_basis
from .route import classify,extract
from .local import retention


class Internal(unittest.TestCase):
    def test_signal(self):
        x = levels()
        self.assertTrue(np.isfinite(x).all() and (np.diff(x)>.1).all())
        self.assertEqual(x[2],0.)
        for e in (-.049,0.,.049):
            decoded = ALPHABET[np.argmin(abs((x+e)[:,None]-x),axis=-1)]
            np.testing.assert_array_equal(decoded,ALPHABET)

    def test_grid(self):
        v = ['cup','cup cake','ball']
        c = np.array([[1,0,0,0],[-3,1,0,0],[0,0,0,.5]],np.float32)
        t = ['cup', 'cup CAKE', 'cup ball', 'ball ball', 'ball', 'unlisted']
        self.assertEqual(classify(extract(t,v,c)).tolist(),[1,2,1,4,0,0])

    def test_no_gold(self):
        c = dct_basis(128)
        d = 128
        a = np.sqrt(12*d)/8*c[:,40:60].T + np.sqrt(d)/8*c[:,4:8].sum(axis=1)
        np.testing.assert_allclose(np.linalg.norm(a,axis=1),np.sqrt(d)/2)
        np.testing.assert_allclose(2*a@c[:,40:60], np.eye(20)*np.sqrt(.75*d),atol=1e-12)

    def test_pins(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            p = folder/'body.json'
            value = json.dumps({'preset':'0.1B','width':1024,'factors_sha256':'wrong'}).encode()
            p.write_bytes(value)
            np.save(folder/'factors.npy',np.zeros((4,1024),dtype=np.float32))
            for h in ['bad',sha256(value).hexdigest()]:
                with self.assertRaises(ValueError):
                    restore(folder,folder,folder,h)
            self.assertFalse((folder/'0.1B').exists())

    def test_mask(self):
        series = [{'y':[0]*10}]
        a = np.zeros((1,128,4),np.float32)
        b = np.ones_like(a)
        b[0,7:9,0] = 0
        out = retention(series,a,b)
        self.assertEqual(out['threshold_flips'],0)
        b[0,8,0] = 1
        out = retention(series,a,b)
        self.assertEqual((out['threshold_flips'],out['n']),(1,2))
