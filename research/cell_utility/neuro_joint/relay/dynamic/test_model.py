from unittest import TestCase

import numpy as np

from ..model import bce
from .model import (SLOTS, VOTE_BYTES, broadcast, controller, features, forward, gradient,
                    uplink, votes, weights)


class Derivatives(TestCase):
    def test_expectation_gradient(self):
        rng = np.random.default_rng(31)
        x = rng.normal(size=(7,320))
        y = np.array([0.,1.,0.,0.,0.,1.,1.])
        p = weights(3,1,"sample",np.float64)
        p["context"][:] = [.3,-.9,.8,.2]
        gate = votes(3,np.float64)
        def objective():
            out = np.zeros(len(y))
            for action in ("forward","reverse"):
                logits,tape = forward(p,gate,x,action,wire=False)
                prob = tape[-2]
                w = prob if action=="reverse" else 1-prob
                out += w*(np.logaddexp(0.,logits)-y*logits)
            return out.mean()
        differentials = []
        for action in ("forward","reverse"):
            logits,tape = forward(p,gate,x,action,wire=False)
            q = tape[-2]
            d,v = gradient(p,tape,logits,y,1.87,q if action=="reverse" else 1-q)
            differentials.append({**d,**v})
        for key,value in {**p,**gate}.items():
            step = rng.normal(size=value.shape)
            copy = value.copy()
            value[:] = copy+1e-6*step
            right = objective()
            value[:] = copy-1e-6*step
            left = objective()
            value[:] = copy
            expected = np.sum(step*sum(d[key] for d in differentials))
            self.assertAlmostEqual((right-left)/2e-6,expected,places=7)

    def test_frozen_forward_gradients(self):
        rng = np.random.default_rng(91)
        x = rng.normal(size=(10,320))
        y = np.arange(10)%2
        for arm in ("mlp","parallel","dynamic"):
            p = weights(3,2,arm,np.float64)
            gate = votes(3,np.float64)
            logits,tape = forward(p,gate,x,arm,wire=False)
            d,dv = gradient(p,tape,logits,y)
            self.assertIsNone(dv)
            for key,value in p.items():
                step = rng.normal(size=value.shape)
                copy = value.copy()
                value[:] = copy+1e-6*step
                right = bce(forward(p,gate,x,arm,wire=False)[0],y)
                value[:] = copy-1e-6*step
                left = bce(forward(p,gate,x,arm,wire=False)[0],y)
                value[:] = copy
                self.assertAlmostEqual((right-left)/2e-6,np.sum(step*d[key]),places=7)

    def test_controller_payload_and_order(self):
        x = np.random.default_rng(49).normal(size=(11,320)).astype(np.float32)
        gate = votes(4)
        n = len(x)
        packet = uplink(features(x),gate)
        down = controller(packet,n,gate["intercept"])
        self.assertEqual(len(packet),n*VOTE_BYTES)
        self.assertEqual(len(down),n*VOTE_BYTES)
        with self.assertRaises(ValueError):
            controller(packet[:-1],n,gate["intercept"])
        with self.assertRaises(ValueError):
            broadcast(bytes([down[0]^1])+down[1:],n)
        with self.assertRaises(ValueError):
            controller(np.full((8,n),np.nan,dtype="<f4").tobytes(),n,gate["intercept"])
        p = weights(7,2,"dynamic")
        ref = {}
        for policy in ("forward","reverse","dynamic","parallel"):
            scores,tape = forward(p,gate,x,policy)
            ref[policy] = scores
            ordinary = forward(p,gate,x,policy,wire=False)[0]
            np.testing.assert_array_equal(scores,ordinary)
            if policy=="dynamic":
                self.assertTrue(tape[-1].any() and not tape[-1].all())
                np.testing.assert_array_equal(np.where(tape[-1],ref["reverse"],ref["forward"]),scores)

    def test_slots(self):
        for name in ("mlp","large","parallel","dynamic","random"):
            p = weights(7,2,name)
            if name!="large":
                p.update(votes(7))
            self.assertEqual(sum(v.size for v in p.values()),SLOTS)
