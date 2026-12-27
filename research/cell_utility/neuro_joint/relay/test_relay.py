import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

import numpy as np

from .corpus import Corpus
from .fit import SEEDS, fit, signature, topology, train, variants
from .graph import BASE, ring
from .model import BYTES
from .scoring import ablation, metrics, resample


HERE = Path(__file__).parent


class TestFixture(TestCase):
    def test_pairing(self):
        rng = np.random.default_rng(46)
        x = rng.standard_normal((4100,320),dtype=np.float32)
        data = Corpus(x,(x[:,1]>0).astype(np.float32),np.arange(len(x)),
                      np.arange(len(x))%2,np.empty(0),{})
        idx = np.arange(len(x))
        _,g,a = fit(data,idx,100,ring(BASE),"ring")
        _,q,b = fit(data,idx,100,ring(BASE),"free")
        self.assertEqual(a["order"],b["order"])
        self.assertEqual(a["initial"],b["initial"])
        self.assertEqual(a["proposals"],7)
        self.assertEqual(a["extra_passes"],7*512)
        self.assertEqual(a["forward_bytes"]-a["backward_bytes"],BYTES*a["extra_passes"])
        _,_,second = fit(data,idx,100,g)
        _,_,control = fit(data,idx,100,q)
        self.assertNotEqual(a["initial"],second["initial"])
        self.assertEqual(second["initial"],control["initial"])
        self.assertEqual(second["order"],control["order"])
        self.assertEqual(control["forward_bytes"],control["backward_bytes"])

    def test_means(self):
        y = np.array([1,1,1,0,0])
        data = Corpus(np.empty((5,320)),y,np.array([0,0,0,1,2]),np.array([0,1,0]),np.empty(0),{})
        rows,m = metrics(data,np.array([1.,0.,1.,.5,0.]))
        self.assertAlmostEqual(m["hit"],(2/3+1)/3)
        self.assertAlmostEqual(m["brier"],(1/3+.25)/3)
        self.assertAlmostEqual(m["balanced"],(2/3+.5)/2)
        self.assertEqual(m["ties"],1)
        self.assertEqual(m["halves"][1],.25)
        ablated = ablation(data.half,[rows+i*.002 for i in range(8)],rows)
        self.assertTrue(ablated["passed"])
        self.assertEqual(ablated["shared"],2)
        ci = resample(np.full((5,2,2),.2))
        np.testing.assert_allclose(ci,.2)

    def test_frozen(self):
        r = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(r["files"],signature())
        self.assertEqual(topology(r["trained"]),r["topology"])
        self.assertEqual(r["slots"],1634)
        for seed in SEEDS:
            source = r["trained"][str(seed)]
            actual = source["refit"]
            g = np.array(source["ring"]["last_graph"])
            q = np.array(source["free"]["last_graph"])
            expected = variants(g,q,seed)
            graphs = [k for k in actual if k!="mlp"]
            self.assertEqual({actual[k]["order"] for k in actual},{actual["mlp"]["order"]})
            self.assertEqual(len({actual[k]["initial"] for k in graphs}),1)
            self.assertEqual(source["free"]["proposals"],source["ring"]["proposals"])
            self.assertNotEqual(source["ring"]["initial"],actual["transfer"]["initial"])
            self.assertEqual(len({actual[k]["forward_bytes"] for k in graphs}),1)
            for k in graphs:
                np.testing.assert_array_equal(actual[k]["graph"],expected[k][0])

    @skipUnless(os.environ.get("RELAY_REBUILD"),"requires public SGD and explicit training replay")
    def test_train(self):
        with TemporaryDirectory() as scratch:
            self.assertEqual(train(os.environ["SGD_TREE"],scratch),
                             json.loads((HERE/"frozen.json").read_text()))
