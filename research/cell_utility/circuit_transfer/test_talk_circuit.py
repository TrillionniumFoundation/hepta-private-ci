import json
import os
from pathlib import Path
import unittest

import numpy as np
from scipy.sparse import csr_matrix

from talk_circuit import Circuit,Local,METHODS,STEPS,certify
from talk_circuit_run import exercise,inputs
from talk_data import HERE
from talk_port import paired


class Products(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(563)
        x = rng.integers(-1,2,(320,264)) * (rng.random((320,264)) < .15)
        x[:,-1] = 1
        self.x = csr_matrix(x.astype(float))
        self.y = rng.integers(0,16,320)
        self.slot = np.arange(260)%4

    def test_apply(self):
        parties = [Local(self.x[:260][self.slot==j],self.y[:260][self.slot==j],np.arange(16))
                   for j in range(4)]
        model = Circuit(parties,64)
        x = self.x[:260,:-1].toarray()
        x -= x.mean(axis=0)
        g = x.T@x+64*np.eye(x.shape[1])
        w = np.random.default_rng(512).normal(size=(x.shape[1],16))
        np.testing.assert_allclose(model.mul(w),g@w,rtol=1e-10,atol=1e-10)
        np.testing.assert_allclose(model.b,x.T@np.eye(16)[self.y[:260]],atol=1e-10)
        for method in METHODS:
            _,solved,_ = next(model.solve(method,(64,)))
            np.testing.assert_allclose(g@solved,model.b,atol=1e-8)

    def test_small(self):
        score,_ = exercise(self.x[:260],self.y[:260],self.slot,self.x[260:],self.y[260:])
        for lane in score["solvers"].values():
            self.assertEqual(lane["64"]["digest"],score["exact"]["digest"])

    def test_tie(self):
        a = np.array([[0.,0.],[1.,.8],[.6,.9]])
        result = certify(a,np.full_like(a,.12),np.array([0,1,1]))
        self.assertEqual(result,dict(accepted=1,different=1,false=0))
        with self.assertRaises(ValueError):
            list(paired([1,2],[1],strict=True))

    def test_receipt(self):
        data = json.loads((HERE/"talk_circuit.json").read_bytes())
        old = json.loads((HERE/"talk_words.json").read_bytes())["settings"]["2048_0"]["direct64"]
        self.assertEqual(data["receivers"],4700)
        self.assertEqual(data["exact"]["digest"],old["digest"])
        for method in METHODS:
            for i in STEPS:
                row = data["solvers"][method][str(i)]
                for key in row["decisions"]:
                    self.assertEqual(key["false"],0)
                    self.assertLessEqual(key["accepted"]+key["different"],4700)

    @unittest.skipUnless(os.getenv("TALK_CACHE"),"TALK_CACHE")
    def test_real(self):
        where = Path(os.environ["TALK_CACHE"])
        value,_ = exercise(*inputs(where,where.parent/"words"))
        expected = json.loads((HERE/"talk_circuit.json").read_bytes())
        self.assertEqual(value,expected)
