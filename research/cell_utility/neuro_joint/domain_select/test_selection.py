"""Independent weighted fits, grouped folds, immutable rankings and temporal resets."""
from hashlib import sha256
import json
import unittest

import numpy as np
from threadpoolctl import threadpool_limits

from ..amplitude.signals import simple,Q
from . import candidate as c, freeze


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(759)
        self.keys=["fake"+str(i) for i in range(11)]
        self.home=set(self.keys[:4])
        self.groups={k:[({"features":rng.integers(0,2,(n,64)).tolist()},rng.integers(0,2,n))
                        for n in (2+i,4)] for i,k in enumerate(self.keys)}
        self.row=c.data(self.groups,self.home,self.keys)

    def test_segments_and_readouts(self):
        views=c.inputs(self.row.raw,self.row.lengths,c.REP)
        raw=simple([ep for k in self.keys for ep,_ in self.groups[k]])
        for i,k in enumerate(("raw","lag","ema")):
            np.testing.assert_array_equal(views[i],raw[k]/Q)
        for kind,width in zip(c.REP,c.DIMS,strict=True):
            z=c.design(views,kind)
            self.assertEqual(z.shape,(len(self.row.y),width))
            self.assertTrue((z[:,-1]==1).all())

    def test_grouped_folds(self):
        cells,folds=c.split(self.keys,self.row)
        self.assertEqual(len(folds),5)
        for mode in ("other","mix"):
            tests=[f.testing for f in folds if f.mode==mode]
            np.testing.assert_array_equal(np.sum(tests,axis=0),np.ones(len(cells)))
        for f in folds:
            ok=np.isin(cells,f.training)
            np.testing.assert_array_equal(~ok,f.testing)
            self.assertFalse(set(self.row.task[ok]) & set(self.row.task[~ok]))
            if f.mode=="other":
                self.assertFalse(set(self.row.domain[ok]) & set(self.row.domain[~ok]))
        retail=c.data(self.groups,set(),self.keys)
        self.assertEqual([f.mode for f in c.split(self.keys,retail)[1]],["mix"]*3)
        small=c.data(self.groups,set(),self.keys[:1])
        self.assertEqual(c.train(small,self.keys[:1])["choice"],"lag_step")

    def test_pooled_stats_without_test_tasks(self):
        cells,folds=c.split(self.keys,self.row)
        z=c.design(c.inputs(self.row.raw,self.row.lengths,c.REP),"pair")
        stats=c.summarize(self.row,z,cells)
        with threadpool_limits(limits=1):
            for fold in folds:
                keep=~fold.testing
                y,task,domain=self.row.y[keep],self.row.task[keep],self.row.domain[keep]
                train=c.Sample(y,task,domain,None,None)
                for mode in c.WEIGHTS:
                    weight=c.weights(train,mode)
                    self.assertAlmostEqual(weight.sum(),len(y))
                    if mode=="task":
                        counts=[weight[task==k].sum() for k in np.unique(task)]
                        self.assertAlmostEqual(max(counts),min(counts))
                    if mode=="domain":
                        counts=[weight[domain==k].sum() for k in np.unique(domain)]
                        self.assertAlmostEqual(max(counts),min(counts))
                    x=z[keep]*np.sqrt(weight[:,None])
                    p=np.linalg.solve(x.T@x+c.RIDGE*np.eye(129),x.T@(y*np.sqrt(weight)))
                    np.testing.assert_allclose(p,c.pooled(stats,fold.training,mode),atol=1e-10,rtol=1e-10)

    def test_ties_and_rare_labels(self):
        ranks={k:[.6,.7] for k in c.LABELS}
        self.assertEqual(c.choose(ranks),"now_step")
        ranks["trace_domain"]=[.61,.69]
        self.assertEqual(c.choose(ranks),"trace_domain")
        ranks["ema_task"]=[.61,.69]
        self.assertEqual(c.choose(ranks),"ema_task")
        rates=c.score(np.ones(4),np.array([0,0,1,1]),np.array([1,-1,-1,-1]))
        self.assertEqual(rates,[.25,.25,.25])

    def test_frozen(self):
        record=freeze.HERE/"lock.json"
        if not record.exists():
            self.skipTest("no selection lock")
        content=json.loads(record.read_bytes())
        for path,expected in content["sources"].items():
            self.assertEqual(sha256((freeze.HERE/path).read_bytes()).hexdigest(),expected)
        self.assertEqual(set(content["discovery"]),set(freeze.CASES))
        for path in content["discovery"].values():
            self.assertEqual([v["tasks"] for v in path],[81,74,73,66,65,58,57])
            for stage in path:
                self.assertEqual(len(stage["ranks"]),19)
                self.assertEqual(stage["tasks"],stage["airline"]+stage["retail"])
                expected=c.choose({k:stage["ranks"][k] for k in c.LABELS})
                self.assertEqual(stage["choice"],expected)
                self.assertEqual(stage["ranks"][expected],c.rank(stage["selected"]))
