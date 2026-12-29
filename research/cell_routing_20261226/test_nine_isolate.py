from pathlib import Path
from unittest import TestCase

from nine_cost_check import read,unpack,source
from nine_isolate_check import RAW,verify,analyze


class Isolated(TestCase):
    root = Path(__file__).resolve().parent

    def setUp(self):
        self.doc = source(self.root/"nine_isolate.json",RAW)
        pair,self.old,prior = read(self.root)
        self.base = unpack(pair,self.old,prior)

    def test_all(self):
        r = analyze(self.root)
        self.assertEqual((r["processes"],r["pmfs"],r["forwards"]),(72,147456,543846))
        self.assertEqual(set(r["panels"]),{"AB","BA","both"})

    def test_same_model(self):
        self.doc["rows"][0]["label"] = self.doc["rows"][1]["label"]
        with self.assertRaisesRegex(ValueError,"schedule"):
            verify(self.doc,self.old,self.base)

    def test_swap_blocks(self):
        x = self.doc["rows"]
        x[0],x[5] = x[5],x[0]
        with self.assertRaisesRegex(ValueError,"schedule"):
            verify(self.doc,self.old,self.base)

    def test_missing_pass(self):
        self.doc["rows"].pop()
        with self.assertRaises(ValueError):
            verify(self.doc,self.old,self.base)

    def test_wrong_flow(self):
        self.doc["rows"][8]["totals"][2][3] += .0001
        with self.assertRaisesRegex(ValueError,"coverage"):
            verify(self.doc,self.old,self.base)

    def test_invalid_clock(self):
        self.doc["rows"][10]["totals"][1][4] = float("nan")
        with self.assertRaisesRegex(ValueError,"time"):
            verify(self.doc,self.old,self.base)
