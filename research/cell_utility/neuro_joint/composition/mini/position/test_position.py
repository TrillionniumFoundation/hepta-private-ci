import json
from math import exp, log
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..adapt.weights import blend, position
from ..source import END, INDEX, WORDS
from .protocol import (HEADER, TABLES, bins, contribution, decode, epsilon, noise,
                       packet, prior, quantize, release, restore, wire)
from .scoring import K, dense, many
from .study import run


HERE = Path(__file__).parent


class Counts(TestCase):
    def test_identity_sensitivity(self):
        a = contribution([INDEX[(0,0,0)]]*4)
        b = contribution([INDEX[(1,1,1)]]*4)
        for n in (4,9):
            self.assertEqual(abs(bins(a,n)-bins(b,n)).sum(),24)
            self.assertEqual(abs(bins(a,n)-bins(contribution([]),n)).sum(),12)
        self.assertEqual(contribution([INDEX[(END,)*3]]).sum(),1)
        self.assertEqual(contribution([INDEX[(1,END,END)]]).sum(),2)
        for labels in ([0]*5,[-1],[len(WORDS)]):
            with self.assertRaises(ValueError):
                contribution(labels)

    def test_prior(self):
        labels = np.arange(len(WORDS))
        table = sum(contribution([k]) for k in labels)
        np.testing.assert_array_equal(prior(table[None])[0],position(labels))
        reduced = restore(bins(table,4))
        np.testing.assert_allclose(reduced.sum(axis=1),table.sum(axis=1))
        np.testing.assert_array_equal(reduced[:,2],reduced[:,7])
        np.testing.assert_allclose(prior(reduced[None]).sum(),1.)
        self.assertEqual(prior(np.zeros((1,3,9)))[0,INDEX[(END,)*3]],1/9)

    def test_wire(self):
        self.assertEqual(HEADER.size,19)
        for (n,bits),cost in zip(TABLES,[146,92,72,86,62,54],strict=True):
            rows = np.arange(3*n).reshape(3,n)*8000-2
            raw = packet(rows,n,bits,4)
            self.assertEqual(2*len(raw),cost)
            self.assertEqual(packet(decode(raw,n,bits,4),n,bits,4),raw)
            for changed in (raw[:-1],raw+b'\x00',b'X'+raw[1:]):
                with self.assertRaises(ValueError):
                    decode(changed,n,bits,4)
            with self.assertRaises(ValueError):
                decode(raw,n,bits,3)
            with self.assertRaises(ValueError):
                decode(raw,13-n,bits,4)
            if bits==5:
                with self.assertRaises(ValueError):
                    decode(raw[:-1]+bytes([raw[-1]|128]),n,bits,4)
            got,charge = wire(rows[None],n,bits,4)
            self.assertEqual(2*charge,cost)
            np.testing.assert_array_equal(got[0],restore(decode(raw,n,bits,4)))
        np.testing.assert_array_equal(quantize(np.array([-4,3,4,11,12,244,252,123456]),5),
                                     [0,0,1,1,2,31,31,31])

    def test_ratios_and_horizon(self):
        # Exact extremizer for the ideal unbounded release.
        a = contribution([INDEX[(0,0,0)]]*4)
        b = contribution([INDEX[(1,1,1)]]*4)
        for scale in (3,6,12,24):
            r = scale/(scale+1)
            def pmf(x):
                return (1-r)/(1+r)*r**abs(x)
            self.assertAlmostEqual(log(np.prod(pmf(a-a)/pmf(a-b))),epsilon(scale))
            self.assertAlmostEqual(pmf(0)/pmf(-1),exp(epsilon(scale)/24))
        for rounds in (1,2,4):
            self.assertLess(epsilon(rounds*6,rounds),4)
        self.assertGreater(epsilon(6,2),4)

    def test_schedule_and_noise_reuse_counterexample(self):
        table = contribution([])
        reference = noise(6,4,(4,1,2))
        np.testing.assert_array_equal(reference,release(table,4,6,1,2,4))
        for salt in ((4,0,2),(4,1,3),(2,1,2)):
            self.assertFalse(np.array_equal(reference,noise(6,4,salt)))
        # Shared ideal noise has positive probability of being zero. For
        # one differing slot this separates the released payloads. For
        # an empty slot their equality is certain under any shared noise.
        added = contribution([INDEX[(0,0,0)]]*4)
        def payload(x,z,v):
            return packet(bins(x,4)+z,4,5,v)[HEADER.size:]
        self.assertNotEqual(payload(added,0,0),payload(table,0,1))
        for z in reference:
            self.assertEqual(payload(table,z,0),payload(table,z,1))


class Audit(TestCase):
    def test_dense_equivalence(self):
        rng = np.random.default_rng(210)
        local = np.ones((7,K))
        local[:,[0,1,200,300,580]] += rng.integers(0,9,(7,5))
        local[1] = 1
        local /= local.sum(axis=1,keepdims=True)
        donors = rng.integers(0,10,(12,K)).astype(float)
        donors[-1] = 1
        donors /= donors.sum(axis=1,keepdims=True)
        donors[-1,330] += 8e-16
        donors[-1,331] -= 8e-16
        labels = np.tile(np.arange(K),len(local))
        index = np.repeat(np.arange(len(local)),K)
        for w in (1.,1/3,.2,0.):
            sparse = many(donors,local,w,index,labels)
            for i,q in enumerate(donors):
                full = dense(blend(q,local,w)[index],labels)
                np.testing.assert_allclose(full,sparse[i],atol=1e-12,rtol=0)

    def test_controls_and_accounting(self):
        old = json.loads((HERE.parent/"decompose"/"results.json").read_text())["results"]
        new = json.loads((HERE/"results.json").read_text())
        for m,panel in new["fresh"]["panels"].items():
            for control in ("g9_q16_b0","local","pooled","uniform"):
                k = "phase" if control=="g9_q16_b0" else control
                for d,metrics in panel[control].items():
                    domain,group = (d,"all") if d in old else ("overall",d)
                    scores = old[domain][m][group]["scores"][k]
                    for key,value in metrics.items():
                        self.assertAlmostEqual(value,scores[key],places=13)
        for arm in new["withdrawal"]["variants"].values():
            n = len(arm["versions"])
            self.assertEqual(n,arm["publications_per_source"])
            self.assertEqual(n*162,arm["all_transmissions"])
            self.assertEqual(n*54,arm["bytes_per_receiver"])
            self.assertEqual(arm["versions"][-1]["withdrawn"],3)
        self.assertEqual(new["fresh"]["passed"],all(new["fresh"]["tests"].values()))

    @skipUnless(os.environ.get("MINI_TREE"),"pinned public archives required")
    def test_full(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),json.loads((HERE/"results.json").read_text()))
