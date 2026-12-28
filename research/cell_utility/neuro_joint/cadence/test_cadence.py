"""Synthetic time buckets, incremental contexts and observed decision checks."""
from hashlib import sha256
import json
import unittest

import numpy as np
from threadpoolctl import threadpool_limits

from . import study, stream as a


class CadenceTest(unittest.TestCase):
    def test_no_split_tasks(self):
        ids = np.array(["sample"+str(i) for i in range(103)]*2)
        seq = [dict(features=[[j]]) for j in ids]
        sets = a.partition(seq, np.zeros(len(seq)), ids)
        self.assertEqual([len(keys) for _,keys in sets], [30]+[22]*8)
        seen = set()
        for batch, _ in sets:
            current = {ep["features"][0][0] for ep in batch}
            self.assertEqual(len(current)*2, len(batch))
            self.assertFalse(seen & current)
            seen.update(current)

    def test_stale_checkpoint_cannot_use_future_refresh(self):
        sample = {("bp",i):np.ones((3, 4001))*float(i)/10 for i in range(9)}
        costs = {1:{"bp":dict(total=dict(cpu_ms=2.,wall_ms=2.))},
                 8:{"bp":dict(total=dict(cpu_ms=1.,wall_ms=1.))}}
        result = study.compare({"test":sample}, costs)
        self.assertEqual(result[8]["bp"]["worst"]["model"], 0)
        self.assertEqual(result[8]["bp"]["worst"]["step"], 7)
        self.assertEqual(result[8]["bp"]["meets"], 2)
        self.assertFalse(result[8]["bp"]["eligible"])

    def test_native_cached(self):
        rng = np.random.default_rng(775)
        x = rng.integers(0, 2, (69,4,64)).astype(float)
        x[:,2:] = rng.integers(0, 16, (69,2,64))/16.
        y = rng.choice((-1.,1.), 69)
        with threadpool_limits(limits=1), a.backend() as (dll,_):
            for name in a.METHODS:
                hot,_,_ = a.process(dll,x,y,[19,35,69],name,1)
                coarse,_,_ = a.process(dll,x,y,[19,35,69],name,2)
                np.testing.assert_allclose(hot[2],coarse[2],rtol=1e-8,atol=1e-8)
                if name != "frozen":
                    cold,_,_ = a.process(dll,x,y,[69],name,1)
                    np.testing.assert_allclose(hot[2],cold[0],rtol=1e-8,atol=1e-8)
            with a.Readout(dll,"lag") as state:
                with self.assertRaises(ValueError):
                    state.add(x[:-1], y)

    def test_recording(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("full trial needed")
        r=json.loads(path.read_bytes())
        for version in (r, json.loads((study.HERE/"verification.json").read_bytes())):
            for f,h in version["sources"].items():
                self.assertEqual(sha256((study.HERE/f).read_bytes()).hexdigest(), h)
        t = r["training"]
        self.assertEqual(t["crossover"][-1]["rows"], 7725)
        self.assertEqual([q["tasks"] for q in t["crossover"]],list(range(15,104,11)))
        self.assertLess(max(t["fresh_max_error"].values()),1e-6)
        self.assertLess(t["largest_cadence_error"], 1e-6)
        for period, models in r["deployment"].items():
            for name, test in models.items():
                self.assertEqual(test["meets"],sum(test["qualifies"]))
                self.assertEqual(len(t["timing"][period][name]["steps"]),1+8//int(period))
                if test["eligible"]:
                    self.assertTrue(test["all"])
        self.assertEqual(r["deployment"]["1"]["bp"]["meets"],9)
