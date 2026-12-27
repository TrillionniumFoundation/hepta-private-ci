import json
import math
import os
from pathlib import Path
from unittest import TestCase,skipUnless

import numpy as np

from prefix import Q
from ..numeric import Native
from ..source import END, INDEX, WORDS
from .decode import Material,exact,freeze,issue
from .machine import ACTIONS, GENERATED, Machine, counts, evidence, match, prune
from .study import novelty,run


HERE = Path(__file__).parent


def fixture():
    rich = [tuple([s]*5) for s in (0,8,13,16)]
    keys = [((),(x[0]//8,),(x[0]//8,)*2,(x[0]//8,)*5,x) for x in rich]
    targets = [(0,1,END),(2,2,2),(END,END,END),(3,END,END)]
    return Material(tuple(keys),np.array([INDEX[t] for t in targets]))


class SuffixTests(TestCase):
    def test_unseen_and_adjacent_pairs(self):
        new,covered = novelty([(1,1,2),(1,2,3)],[(1,1,1),(1,2,3),(1,2,7)])
        np.testing.assert_array_equal(new,[True,False,True])
        np.testing.assert_array_equal(covered,[True,False,False])

    def test_evidence_and_posterior(self):
        x = np.array([2,1,0,0,0,0,0,0,0])
        self.assertAlmostEqual(math.exp(evidence(x)),(.5/4.5)*(1.5/5.5)*(.5/6.5))
        table = counts(fixture(),"pruned")
        self.assertEqual(table[()].sum(),9)
        self.assertEqual(table[(GENERATED,)][1],1)
        self.assertEqual(table[(GENERATED+1,)][END],1)
        self.assertNotIn((GENERATED+END,),table)
        retained,_,leaves = prune(table)
        self.assertTrue(0<leaves<=len(retained))

    def test_forward_online_agreement(self):
        # Selected suffix (4,5,6) requires a transient prefix (4,5).
        selected = ((),(2,),(6,),(5,6),(4,5,6),(64,),(6,64))
        m = Machine("pruned",selected)
        self.assertGreater(len(m.transitions),len(selected))
        state,history = 0,()
        for v in (2,4,5,6,64,7,8,4,5,6,5):
            state = m.transitions[state,v]
            history += (v,)
            self.assertEqual(m.out[state],match(history,m.index))
        self.assertEqual(len(m.route((4,2,4,5,6))),73)

    def test_decoder_exhaustion(self):
        table = np.zeros((1,73,ACTIONS),dtype=np.int64)
        table[0,:,END] = Q
        table[0,0,[END,1]] = [Q//2,Q//2]
        table[0,2,[END,2]] = [Q//2,Q//2]
        output = exact(table)
        self.assertEqual(output.best[0],INDEX[(END,END,END)])
        self.assertEqual(output.p[0,INDEX[(1,2,END)]],.25)
        self.assertEqual(output.p[0,INDEX[(1,END,END)]],.25)

    def test_closed_loop_without_scoring_truth(self):
        data = fixture()
        models = freeze(data,Native(None))
        unseen = ((),(1,),(1,1),(1,1,1,1,1),(8,8,8,8,10))
        result = issue(models,[unseen,unseen])
        for policy in result.values():
            np.testing.assert_array_equal(policy.p[0],policy.p[1])
            np.testing.assert_allclose(policy.p.sum(1),1.)
            self.assertTrue((policy.best<len(WORDS)).all())


class Rebuild(TestCase):
    def test_inventory(self):
        d = json.loads((HERE/"results.json").read_text())
        for view in ("pooled","omitted"):
            overall = d[view]["overall"]
            self.assertEqual(overall["all"]["trials"],370)
            self.assertEqual(overall["all"]["population"],372)
            for name in ("input","target","category"):
                self.assertLessEqual(overall[name+"_combination"]["trials"],
                                     overall[name+"_new"]["trials"])
        prior = json.loads((HERE.parent/"horizon"/"results.json").read_text())
        control = prior["results"]["5"]["panels"]["overall"]["scores"]
        for key,name in (("direct","direct"),("rich","full_best"),("copy","copy")):
            model = d["pooled"]["overall"]["all"]["scores"][key]
            self.assertAlmostEqual(model["path"],control[name]["hit"])
            self.assertAlmostEqual(model["brier"],control[name]["brier"])

    @skipUnless(os.environ.get("CELL_BIN") and os.environ.get("MINI_TREE"),
                "native replay and public pinned archives required")
    def test_full(self):
        result = run(os.environ["MINI_TREE"],Path(os.environ["CELL_BIN"])/"replay")
        self.assertEqual(result,json.loads((HERE/"results.json").read_text()))
