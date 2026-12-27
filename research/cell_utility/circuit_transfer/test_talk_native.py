import json
import os
from pathlib import Path
import unittest

import numpy as np
import scipy.sparse as sp

import native_head as native
from talk_data import HERE
from talk_native import SIZE,certify,separation,stage_features,stage_weights
from talk_native_run import run,inputs


class NativeReadout(unittest.TestCase):
    def test_rescale(self):
        rng = np.random.default_rng(136)
        x = rng.integers(-3,4,(31,SIZE))
        x[:,-1] = 1
        q = rng.integers(-native.Q*2,native.Q*2+1,(SIZE,17))
        a = stage_features(sp.csr_matrix(x))
        pieces = stage_weights(q)
        w = np.hstack([np.frombuffer(p,"<u4").reshape(-1,8).astype(np.int64)-8*native.Q for p in pieces])
        scores = a@w
        self.assertTrue(np.array_equal(scores[:,:17],(x@q)*native.Q))
        self.assertFalse(scores[:,17:].any())
        self.assertLess(native.DIM*8*native.Q**2,1<<63)
        for i in (-4,4):
            x[0,5] = i
            with self.assertRaises(ValueError):
                stage_features(sp.csr_matrix(x))
        q[0,1] = 2*native.Q+1
        with self.assertRaises(ValueError):
            stage_weights(q)

    def test_cancel(self):
        table = np.array([[1,1],[1,0],[1,1],[0,1]])
        np.testing.assert_array_equal(separation(table),[[0,2],[2,0]])
        result = certify(np.array([[5,4],[5,4],[4,6]]),separation(table),np.array([1,2,1]),np.array([0,1,1]))
        self.assertEqual(result,dict(different=1,accepted=1,conflicts=0))

    def test_record(self):
        r = json.loads((HERE/"talk_native.json").read_bytes())
        self.assertEqual(r["checked"],r["rows"]*r["cols"])
        self.assertEqual({v["digest"] for v in r["summary"].values()},{r["levels"]["24"]["digest"]})
        self.assertEqual(r["summary"]["native"]["transport"],[40,40*(16+4*8*native.DIM)+
                         20*8*r["terms"]+8*160*r["rows"]])
        self.assertEqual([s["accepted"] for s in r["levels"]["24"]["checks"]],[4699,4691])
        self.assertEqual([s["different"] for s in r["levels"]["16"]["checks"]],[2,4])

    @unittest.skipUnless(all(os.getenv(k) for k in ("TM_COMPILER","HIA","TALK_CACHE")),"native toolchain")
    def test_actual(self):
        p = Path(os.environ["TALK_CACHE"])
        result,_ = run(Path(os.environ["HIA"]),Path(os.environ["TM_COMPILER"]),inputs(p,p.parent/"words"))
        self.assertEqual(result,json.loads((HERE/"talk_native.json").read_bytes()))
