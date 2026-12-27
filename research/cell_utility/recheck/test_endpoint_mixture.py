"""Run with the original bound trees and object store, or use the saved-only tests."""
from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest
from .endpoint_mixture import load,check,gate,sub

ROOT = Path(__file__).parent


class Saved(unittest.TestCase):
    def test_cost_ties(self):
        self.assertTrue(gate(dict(mean=0,calls=0,risk=0,J=F(1,10**40))))
        self.assertFalse(gate(dict(mean=0,calls=0,risk=0,J=0)))
        self.assertFalse(gate(dict(mean=-F(1,10**40),calls=2,risk=2,J=1)))
        self.assertEqual(sub((1,2),(0,7)),(-6,2))

    def test_floors(self):
        d = json.loads((ROOT/"endpoint_mixture.json").read_text())
        self.assertEqual(d["finite"],[])
        self.assertEqual(len(d["loss"]),12)
        for g,floor in d["per_activation"].items():
            items = [F(v["exact"]) for k,v in d["loss"].items() if k.startswith(g+"/")]
            self.assertEqual(len(items),4)
            self.assertEqual(min(items),F(floor["exact"]))
            self.assertEqual(floor["lower_ppb"],min(items)*10**9//1)
            self.assertGreater(min(items),0)
        self.assertTrue(all(F(x[0])>0 for x in d["cvar_pooled_minus_strata"].values()))


@unittest.skipUnless("ENDPOINT_TREES" in os.environ,"needs source Git objects")
class Inputs(unittest.TestCase):
    def test_bindings(self):
        data = load(os.environ["ENDPOINT_TREES"],os.environ["ENDPOINT_OBJECTS"])
        self.assertEqual(check(*data),json.loads((ROOT/"endpoint_mixture.json").read_text()))
        replacements = [
            (0,("summaries",0,"independent_observations"),256),
            (0,("summaries",0,"finite_sample_inequalities_pass"),True),
            (0,("binding","candidate_bindings","adam","sha256"),"0"*64),
            (1,("differences",0,"improvement_intervals","J",0),"0"),
            (1,("rows",0,"mean",0),"-3"),
            (1,("rows",0,"label"),"adam"),
            (1,("rows",0,"law"),"independent"),
            (2,("methods","adam","selected_tick"),2),
        ]
        for index,path,value in replacements:
            docs = deepcopy(data)
            item = docs[index]
            for k in path[:-1]:
                item = item[k]
            item[path[-1]] = value
            with self.subTest(path=path),self.assertRaises(ValueError):
                check(*docs)
