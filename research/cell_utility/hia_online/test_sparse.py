import json
import struct
import unittest

import numpy as np
from scipy.sparse import csr_matrix

from prefix import Q
from .sparse_io import HERE,N,OFFSET,WIDTH,examples,pack,trunc


class Sparse(unittest.TestCase):
    def test_round(self):
        values = np.array([-Q-1,-Q,-Q+1,-1,0,1,Q-1,Q,Q+1],dtype=np.int64)
        self.assertEqual(trunc(values).tolist(),[-1,-1,0,0,0,0,0,1,1])

    def test_wire(self):
        raw,cap,code,z = examples()["signed"]
        self.assertEqual(struct.unpack_from("<4sIII",raw),(b"HSP1",5,9,N))
        self.assertEqual(len(raw),OFFSET+8*9)
        self.assertEqual(struct.unpack_from("<II",raw,16),(8*Q+1,8*Q-1))
        self.assertEqual(struct.unpack_from("<II",raw,len(raw)-8),(N-1,2*Q))
        self.assertEqual(z[:3].tolist(),[[0,0],[-1,1],[8*Q,-8*Q]])
        self.assertGreaterEqual(cap,z.nbytes)
        self.assertEqual(code,0)

    def test_bounds(self):
        x = np.zeros((1,N),dtype=np.int64)
        w = np.zeros((N,2),dtype=np.int64)
        with self.assertRaises(ValueError):
            pack(csr_matrix(x),w)
        x[0,-1] = Q
        x[0,:WIDTH] = -1
        with self.assertRaises(ValueError):
            pack(csr_matrix(x),w)
        x[0,0] = 0
        pack(csr_matrix(x),w)
        w[0,1] = -8*Q-1
        with self.assertRaises(ValueError):
            pack(csr_matrix(x),w)

    def test_extreme(self):
        report = json.loads((HERE/"sparse_checks.json").read_bytes())
        trials = examples()
        self.assertEqual(report["status"],{k:v[2] for k,v in trials.items()})
        self.assertFalse(report["meta"]["build"]["fallback_used"])
        self.assertFalse(report["meta"]["build"]["python_emitter_used"])
        expected = 8*WIDTH*Q
        self.assertEqual(trials["extreme"][-1][0].tolist(),[expected,-expected])
        self.assertGreater(expected,2**31)
