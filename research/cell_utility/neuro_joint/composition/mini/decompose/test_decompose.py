from collections import Counter
import json
import os
from pathlib import Path
from unittest import TestCase,skipUnless

import numpy as np

from ..adapt.test_adapt import group
from ..adapt.wire import pack,unpack
from .study import ARMS, assess, effects, run
from .views import DRAWS,LocalRows,View,control,join,standalone


HERE = Path(__file__).parent


class MatchTests(TestCase):
    def setUp(self):
        self.sources = tuple(unpack(pack(group(x)))[0] for x in
             ([(1,581),(12,2),(2,1)],[(8,330),(8,230),(14,91),(62,237)]))

    def test_permutations(self):
        original = join(self.sources)
        expected = Counter(zip(original.inputs,original.paths,strict=True))
        for seed in DRAWS:
            broken = control(self.sources,"labels",seed,"telecom")
            for old,new in zip(self.sources,broken,strict=True):
                self.assertEqual(old.inputs,new.inputs)
                self.assertEqual(Counter(old.paths),Counter(new.paths))
            moved = join(control(self.sources,"sources",seed,"telecom"))
            self.assertEqual(expected,Counter(zip(moved.inputs,moved.paths,strict=True)))

    def test_source_pool_invariant(self):
        queries = join(self.sources).inputs
        before = View.compile(self.sources,queries)
        shuffled = control(self.sources,"sources",DRAWS[0],"airline")
        after = View.compile(shuffled,queries)
        for k in ("pooled","background","root","marginal","phase"):
            np.testing.assert_allclose(before.fixed[k],after.fixed[k],rtol=0,atol=1e-14)
        self.assertEqual(standalone(self.sources[0]),dict(path=31,phase=73))

    def test_telescoping(self):
        all_rows = join(self.sources)
        views = View.compile(self.sources,all_rows.inputs)
        q = np.full_like(views.a,1./views.a.shape[1])
        rows = views.issue(LocalRows(0,(),q))
        index = np.arange(len(q))
        metrics = assess(rows,index,all_rows.paths,ARMS)
        terms = effects(rows,index,all_rows.paths,metrics)
        np.testing.assert_allclose(terms.sum(axis=2),np.diff(metrics[:,:5,1],axis=1),
                                   atol=1e-12,rtol=0)
        self.assertTrue((terms[:,:,1]>=0.).all())
        np.testing.assert_array_equal(rows["current"],rows["routed"])


class Audit(TestCase):
    def test_previous_fixed_rule(self):
        previous = json.loads((HERE.parent/"adapt"/"results.json").read_text())
        current = json.loads((HERE/"results.json").read_text())
        for d,panels in current["results"].items():
            for m,cohorts in panels.items():
                for k,panel in cohorts.items():
                    old = previous["results"][d][m][k]
                    self.assertEqual(panel["trials"],old["trials"])
                    for one,two in (("routed","fixed"),("local","local")):
                        for metric,value in panel["scores"][one].items():
                            self.assertAlmostEqual(value,old["scores"][two][metric])
                    if m=="16":
                        summary = panel["random"]["sources"]["pooled"]
                        self.assertAlmostEqual(summary["brier"],panel["scores"]["pooled"]["brier"])
                        self.assertEqual(summary["lower_brier"],0)

    @skipUnless(os.environ.get("MINI_TREE"),"public pinned simulations required")
    def test_full(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),json.loads((HERE/"results.json").read_text()))
