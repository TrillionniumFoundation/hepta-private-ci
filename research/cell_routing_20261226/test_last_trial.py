"""Check frozen training window, zero supervision, and independent full-vocabulary deltas."""
from copy import deepcopy
import json
import unittest
import numpy as np

from last_trial import RECIPES,demonstrations,vocabulary
from last_control import Fixture,mock_traces
from open_decoder import BASE
from open_tasks import examples


class LastTrial(unittest.TestCase):
    def test_histories(self):
        items = list(examples())
        examples_by_source = mock_traces(items)
        before = demonstrations("q",RECIPES,items[:64],examples_by_source)
        locked = json.loads((BASE/"last_control.json").read_bytes())
        self.assertEqual(locked["source"],{k:v[0] for k,v in before.items()})
        self.assertEqual(len(locked["outcomes"])*78,locked["runs"])
        self.assertEqual(len(before["gold"][1]),176)
        self.assertEqual(len(before["other_free"][1]),116)
        self.assertEqual(len(before["pair_free"][1]),176)
        self.assertNotEqual(before["pair_free"][1],before["gold"][1])
        limited = {m:{k:v[:64] for k,v in row.items()} for m,row in examples_by_source.items()}
        self.assertEqual(before,demonstrations("q",RECIPES,items[:64],limited))
        with self.assertRaises(ValueError):
            demonstrations("q",RECIPES,items,limited)

    def test_no_examples(self):
        items = list(examples())
        traces = mock_traces(items)
        for rec in traces["free"].values():
            for row in rec:
                row[2] = False
        res = demonstrations("s",RECIPES,items[:64],traces)
        self.assertEqual(res["pair_free"][1],[])
        self.assertEqual(res["other_free"][1],[])
        traces["free"]["q"][1] = ["","finish",True,[]]
        with self.assertRaises(ValueError):
            demonstrations("s",RECIPES,items[:64],traces)

    def test_vocabulary(self):
        bank = Fixture()
        rng = np.random.default_rng(661)
        original = [(None,x,None,x) for x in rng.normal(size=(32,bank.shape.d))]
        next_ = deepcopy(original)
        next_[17] = (None,-original[17][1],None,-original[17][3])
        result = vocabulary(bank,original,{"same":original,"one":next_})
        self.assertEqual(result["same"]["anchor"]["peak"],0)
        self.assertEqual(result["one"]["anchor"]["change"],0)
        self.assertEqual(result["one"]["held"]["top"],1)
        self.assertAlmostEqual(result["one"]["held"]["peak"],16*result["one"]["held"]["mean"])
