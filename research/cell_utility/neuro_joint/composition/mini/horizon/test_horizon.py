import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase,skipUnless

import numpy as np

from ..source import END, INDEX
from .cuts import CUTS, actions, contexts, prefix, reveal
from .predict import forecast, train
from .study import bounds, run


HERE = Path(__file__).parent


class CutTests(TestCase):
    def test_future_input_not_accessed(self):
        def forbid_next():
            yield 0
            yield 8
            raise AssertionError("future read")
        self.assertEqual(prefix(forbid_next(),2),(0,8))
        self.assertIsNone(prefix(iter([0]),2))
        iterator = iter([0,8])
        self.assertEqual(prefix(iterator,2),(0,8))
        self.assertEqual(reveal(iterator),INDEX[(END,)*3])

    def test_redaction_and_repeat(self):
        def message(name):
            return dict(role="assistant",tool_calls=[dict(name=name)])
        rows = [dict(role="user"),message("get_test"),
                dict(role="user",tool_calls=[dict(name="other")]),
                dict(role="tool",requestor="user"),dict(role="tool",requestor="assistant"),
                message("get_test")]
        obs = prefix(actions(dict(messages=rows)),2)
        self.assertEqual(obs,(8,13))
        self.assertEqual(contexts(obs)[2],(1,1))
        for suffix in ([{"role":"invalid"}],[dict(role="user"),message("cancel")]):
            self.assertEqual(prefix(actions(dict(messages=rows+suffix)),2),obs)

    def test_counts_and_fallback(self):
        train_x = [contexts((0,0)),contexts((8,8))]
        data = SimpleNamespace(k=2,paths=np.array([1,2]),inputs=train_x)
        tables = train(data)
        absent = [contexts((9,9))]
        inherited = forecast(tables,absent,3,4)
        baseline = forecast(tables,absent,2,4)
        np.testing.assert_array_equal(inherited.p,baseline.p)
        self.assertEqual(inherited.best[0],2)
        np.testing.assert_allclose(inherited.p.sum(axis=1),1.,rtol=0,atol=1e-12)


class Limits(TestCase):
    def test_identical_observations(self):
        # Trial-weighted majority 3/4, task-weighted best 1/2.
        keys = ["X"]*4
        y = [1,1,1,2]
        identities = np.array(["A","A","A","B"])
        common = bounds(keys,y,identities,{"X"})
        self.assertEqual(common["hit_max"],.5)
        self.assertEqual(common["brier_min"],.5)
        separate = bounds(["X","X","X","Y"],y,identities,{"X"})
        self.assertEqual(separate["hit_max"],1.)
        self.assertEqual(separate["brier_min"],0.)
        self.assertEqual(separate["single_task_trials"],4)

    def test_prior_scores_and_denominators(self):
        current = json.loads((HERE/"results.json").read_text())["results"]
        prior = json.loads((HERE.parent/"results.json").read_text())["views"]["overall"]["scores"]
        output = current["2"]["panels"]["overall"]["scores"]
        for a,b in (("direct","direct_pair"),("ward","ward8"),("copy","copy")):
            self.assertAlmostEqual(output[a]["hit"],prior[b]["path"])
            self.assertAlmostEqual(output[a]["brier"],prior[b]["brier"])
        for k in CUTS:
            r = current[str(k)]
            audit = r["inventory"]["evaluation"]["overall"]
            self.assertEqual(audit["reached"]+audit["unavailable"],372)
            self.assertEqual(sum(n*m for n,m in enumerate(audit["reached_per_task"])),audit["reached"])
            limits = r["panels"]["overall"]["oracle"]
            self.assertLessEqual(limits["pair"]["hit_max"],limits["rich"]["hit_max"]+1e-12)
            self.assertGreaterEqual(limits["pair"]["brier_min"]+1e-12,limits["rich"]["brier_min"])

    @skipUnless(os.environ.get("CELL_BIN") and os.environ.get("MINI_TREE"),
                "native replay and pinned public archives required")
    def test_full(self):
        result = run(os.environ["MINI_TREE"],Path(os.environ["CELL_BIN"])/"replay")
        self.assertEqual(result,json.loads((HERE/"results.json").read_text()))
