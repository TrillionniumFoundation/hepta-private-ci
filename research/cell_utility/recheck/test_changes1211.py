from fractions import Fraction as F
import json
import unittest

from .changes1211 import HERE, region, saddle


class ProofTests(unittest.TestCase):
    def test_clip_and_degeneracy(self):
        self.assertEqual(region([])["fraction"],"1")
        self.assertEqual(region([(1,-1,0)])["fraction"], "1/2")
        line = region([(1,-1,0),(-1,1,0)])
        self.assertEqual(line["fraction"],"0")
        self.assertTrue(line["corners"])
        self.assertFalse(region([(1,2,3)])["corners"])

    def test_certificates(self):
        with self.assertRaises(ValueError):
            saddle([[F(-1),F(0),F(1)]],
                   dict(tariff=["0","1","0"],mixture=["1"],worst="0"))
        r = json.loads((HERE/"changes1211.json").read_bytes())
        a,b = (r["dispatch"][k] for k in ("role","source"))
        self.assertEqual(F(a["region"]["fraction"]),F(486648,1361305))
        self.assertEqual(F(a["min_weight_supremum"]),F(17,57))
        self.assertEqual(F(a["mac_price_supremum"]),F(34,345*256))
        self.assertFalse(b["region"]["corners"])
        self.assertEqual(F(b["worst"]),F(11,21850))
        self.assertEqual(r["suppliers"]["counts"]["opposite"],25)
        self.assertEqual(sum(v["safe_orders"] for v in r["suppliers"]["panels"].values()),29)
        self.assertEqual(sum(r["local_mcp"]["net_fifths"].values()),0)
