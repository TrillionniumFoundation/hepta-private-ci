import json
import os
from unittest import TestCase, skipUnless

from .fit import HERE
from .scoring import claims,evaluate


class TestScores(TestCase):
    def test_decisions(self):
        fitted = json.loads((HERE/"frozen.json").read_text())
        final = json.loads((HERE/"results.json").read_text())
        self.assertEqual(fitted["stamp"],final["parameters"])
        self.assertEqual(final["tests"],claims(final["panels"]))
        self.assertEqual(final["passed"],all(final["tests"].values()))
        for k,v in final["panels"].items():
            self.assertEqual(fitted["panels"][k]["selected"],v["selected"])
            self.assertEqual(v["test_ranks"][v["selected"]],v["selected_rank"])
            mean = sum(v["scores"][str(j)]["brier"] for j in range(8))/8
            self.assertAlmostEqual(mean,v["candidate_mean"],places=13)
            primary = v["scores"][str(v["selected"])]["brier"]
            self.assertAlmostEqual(primary-mean,v["paired"]["mean"]["brier"][0],places=13)
            for baseline,index in (("numeric","0"),("parallel","parallel"),("mlp","mlp")):
                self.assertAlmostEqual(primary-v["scores"][index]["brier"],
                                       v["paired"][baseline]["brier"][0],places=13)

    @skipUnless(os.environ.get("SELECTION_WORK") and os.environ.get("SGD_TREE"),"requires fitted states")
    def test_replay(self):
        actual = evaluate(os.environ["SGD_TREE"],os.environ["SELECTION_WORK"])
        self.assertEqual(actual,json.loads((HERE/"results.json").read_text()))
