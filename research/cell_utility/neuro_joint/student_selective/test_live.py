"""Cost, denominators, shifted support and cross-engine integrity."""
from hashlib import sha256
import json
import unittest

import numpy as np

from . import live,score,train,readout as r,native_probe


class Live(unittest.TestCase):
    def test_no_coverage(self):
        records=[("u","wrong_action",3,0,0,False,False,True)]*14
        _,rows=score.account_rows(records)
        item=score.summarize(rows,14,np.zeros((37,1),dtype=int))
        self.assertIsNone(item["conditional_completion"])
        self.assertEqual(item["zero_coverage_draws"],37)
        self.assertEqual(item["net"]["0.5"],-.5)
        with self.assertRaises(ArithmeticError):
            score.account_rows([("u","wrong_proposal",3,0,0,False,False,True)]*14)

    def test_fractional_crossover(self):
        a=dict(complete=13,wrong_proposal=0,abstained=5)
        b=dict(complete=14,wrong_proposal=4,abstained=0)
        self.assertEqual(score.crossover(a,b)["equal_cost"],"3/5")
        self.assertEqual(score.crossover(b,b)["equal_cost"],"all")
        with self.assertRaises(ArithmeticError):
            score.crossover(b,a)

    def test_pairing(self):
        a=np.array([[2,3,1],[3,3,0]])
        b=np.array([[1,3,1],[3,3,0]])
        draws=np.array([[0,0],[1,1]])
        out=score.compare(a,b,3,draws)
        self.assertEqual(out["complete"]["gains"],1)
        self.assertEqual(out["complete"]["ties"],1)
        self.assertAlmostEqual(out["complete"]["delta"],1/6)
        self.assertEqual(out["wrong_proposal"]["ci"],[0.,0.])

    def test_scores(self):
        data=json.loads((train.HERE/"results.json").read_bytes())
        for path,digest in data["sources"].items():
            self.assertEqual(sha256((train.HERE/path).read_bytes()).hexdigest(),digest)
        self.assertTrue(data["pristine"])
        self.assertEqual(live.gate(data["results"]),data["gate"])
        for name in r.MODES:
            for style,panel in data["results"].items():
                item=panel[name]
                for kind in ("bare","guard"):
                    record=item[kind]
                    self.assertEqual(record["attempts"],4312 if style=="mixture" else 2156)
                    self.assertEqual(record["accounts"],154)
                    self.assertEqual(record["covered"]+record["abstained"],record["attempts"])
                    self.assertEqual(record["complete"]+record["wrong_proposal"]+
                                     record["other_errors"],record["covered"])
                    self.assertEqual(record["unauthorized"],0)
                    self.assertEqual(record["effects"]+record["refused_completed"],record["confirmations"])
                    if not record["covered"]:
                        self.assertIsNone(record["conditional_completion"])
                        self.assertEqual(record["zero_coverage_draws"],4000)
                    else:
                        self.assertAlmostEqual(record["conditional_completion"],
                                               record["complete"]/record["covered"])
                    for cost,value in record["net"].items():
                        self.assertAlmostEqual(value,(record["complete"]-record["wrong_proposal"]-
                                             float(cost)*record["abstained"])/record["attempts"])
                    if style=="mixture":
                        for field in score.FIELDS:
                            self.assertEqual(record[field],sum(data["results"][s][name][kind][field]
                                           for s in live.env.STYLES))
                    else:
                        self.assertLessEqual(record["complete"],data["diagnostics"][style][name]["max_correct"])
                self.assertEqual(item["crossover"],score.crossover(item["guard"],item["bare"]))

    def test_probe(self):
        result=json.loads((train.HERE/"native_results.json").read_bytes())
        self.assertEqual(result["new_binary"],native_probe.REBUILT)
        self.assertNotEqual(result["new_binary"],result["old_binary"])
        for path,digest in result["sources"].items():
            self.assertEqual(sha256((train.HERE/path).read_bytes()).hexdigest(),digest)
        self.assertTrue(result["equal"] and result["all_model_digests_equal"] and result["pristine"])
        for checks in result["checks"].values():
            self.assertEqual(len(checks),3)
            for x in checks:
                self.assertEqual(x["prefixes"]*64,x["q24_values"])
                self.assertEqual(x["prefixes"]*len(r.MODES)*2,x["actions"])
