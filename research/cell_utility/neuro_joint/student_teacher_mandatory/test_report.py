from fractions import Fraction as F
import json
from unittest import TestCase

from . import evaluate as e


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.output = json.loads((e.HERE/"results.json").read_bytes())
        cls.verify = json.loads((e.HERE/"verified.json").read_bytes())

    def test_anchors(self):
        self.assertEqual(self.verify["files"],e.x.identity())
        self.assertEqual(self.output["files"],e.identity())
        self.assertEqual(sum(self.verify["bank"]["differences"].values()),0)
        self.assertEqual(self.verify["bank"]["blind_choices"],132*24)
        self.assertEqual(self.verify["bank"]["events"],132*3024)

    def test_certificate(self):
        for mode,test in self.output["minimax"].items():
            boundary = F(test["cutoff"])
            size = F(test["strict_risk_fraction"])
            at = F(test["tie_fraction"])
            maximum = F(test["power_fraction"])
            strict = F(test["strict_power_fraction"])
            self.assertTrue(size<e.p.RISK<=size+at)
            self.assertEqual(maximum-strict,boundary*(e.p.RISK-size))
            self.assertEqual(e.p.decimal(maximum),test["power"])
            self.assertEqual(sum(test["critical"]),128)
            moments = self.verify["channels"][mode]
            self.assertEqual(e.x.a.Q0*F(moments["blind_moment"])+(1-e.x.a.Q0)*F(moments["max_color_moment"]),1)
