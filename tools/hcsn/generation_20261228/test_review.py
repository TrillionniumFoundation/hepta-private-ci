from pathlib import Path
import json
import unittest

import numpy as np

from . import birth,experiment,review,world


class Recovery(unittest.TestCase):
    def test_fixed_point_against_fraction(self):
        a = world.world(107,6)
        b = review.draw(107,6)
        for x,y in zip(a,b,strict=True):
            np.testing.assert_array_equal(x,y)
        choice = np.argmax(np.concatenate([np.zeros((6,48,1)),a[3]],axis=2),axis=2).astype("i1")
        expected,feedback,obs = review.evaluate(b,choice)
        self.assertEqual(expected,list(world.raw(a,choice)))
        np.testing.assert_array_equal(feedback,world.observations(a,choice))
        self.assertFalse(obs[:,0].any())
        np.testing.assert_array_equal(abs(obs[:,1:]).sum(axis=-1),(choice[:,:-1]>0))

    def test_analytic_equivalence(self):
        rng = np.random.default_rng(234)
        heads = rng.normal(size=(2,4,1024)).astype("<f4")
        basis = rng.normal(size=(2,4,1024)).astype("<f4")
        a = birth.pack(heads,np.full(2,.25,"<f4"))
        actions = rng.integers(0,5,(5,16),dtype="i1")
        hits = rng.integers(0,2,(5,16),dtype="i1")*(actions!=0)
        child = birth.propose(a,basis,actions,hits)
        recovered,info = review.update(a,(actions,hits),*basis.astype(float))
        self.assertEqual(child,recovered)
        self.assertEqual(info,birth.agreement(actions,hits))

    def test_digits(self):
        for bad in [["45"],["01","01"],["1-"],["444"]]:
            with self.assertRaises(ValueError):
                review.choices(bad,1,2)
        np.testing.assert_array_equal(review.choices(["04"],1,2),[[0,4]])

    def test_comparison(self):
        a = np.array([4,3,5,1,1,1],object)
        b = np.array([5,1,1,1,1,0],object)
        row = experiment.compact_summary(a,b)
        self.assertEqual(review.diff(list(a),list(b),row),(True,True))
        row["net_numerator"] = "2"
        with self.assertRaises(ValueError):
            review.diff(list(a),list(b),row)

    def test_published_scope(self):
        r = review.ROOT
        body = json.loads((r/"results.json").read_bytes())
        evidence = json.loads((r/"recovered.json").read_bytes())
        self.assertEqual(evidence["program"],review.sha(Path(review.__file__).read_bytes()))
        self.assertEqual(evidence["actions_sha256"],review.sha((r/"actions.json").read_bytes()))
        self.assertEqual(evidence["records_sha256"],review.sha((r/"results.json").read_bytes()))
        self.assertEqual(evidence["dense"],4*(24*24+2*96*48)+3*192*48)
        self.assertEqual(evidence["compact"],5*192*48)
        self.assertEqual(evidence["active"],body["final"]["committed"])
        self.assertEqual(all(evidence["eligible"].values()),body["final"]["exclusive_final_pass"])
        self.assertEqual(body["freeze_sha256"],review.PIN)
