from copy import deepcopy
from pathlib import Path
import json
import os
import unittest
import evidence_menu as e
import menu_replay as r


class AcrossRepositories(unittest.TestCase):
    def test_tolerance(self):
        r.same("menu_graph",{"table":{"error":1e-14},"n":1},{"table":{"error":1e-16},"n":1})
        for changed in [dict(n=0,table={"error":0}),dict(n=1,table={"error":1e-8})]:
            with self.assertRaises(ValueError):
                r.same("menu_graph",changed,dict(n=1,table={"error":0}))
        self.assertRaises(ValueError,r.same,"menu",{"production":True},{"production":True})

    def test_snapshot(self):
        d = e.read("evidence_menu")
        self.assertEqual(d["summary"]["verified_actions"],[58632,41760,119568])
        self.assertEqual(d["summary"]["feedback"],[254,489,551,567])
        self.assertEqual(d["publication_seconds"],23*3600+120)
        self.assertEqual(d["history"]["counts"],[459,106])
        self.assertEqual(d["reproduced"],23)
        self.assertFalse(d["production"] or d["settlement"])

    @unittest.skipUnless(os.getenv("CHAIN_TRANSFER"),"need second repository")
    def test_check(self):
        folder = Path(os.environ["CHAIN_TRANSFER"])
        self.assertEqual(e.report(folder),e.read("evidence_menu"))
        r = e.read("menu_replayed")
        r["files"][0]["sha256"] = "0"*64
        self.assertRaises(ValueError,e.payloads,folder,r)

    @unittest.skipUnless(os.getenv("CHAIN_TRANSFER"),"need second repository")
    def test_variations(self):
        data = e.payloads(Path(os.environ["CHAIN_TRANSFER"]),e.read("menu_replayed"))
        for path in [
            ("menu_check","panels","new","oracle_menu"),
            ("menu_graph","paths","learned","cases","0","by_owner",2),
            ("menu_label","results","out2","new"),
            ("menu_budget","rows","source","32","contacts"),
            ("calc_choice","counts","all","received"),
            ("menu_value","verified","solved"),
        ]:
            items = deepcopy(data)
            v = items
            for i in path[:-1]:
                v = v[i]
            v[path[-1]] += 1
            with self.subTest(path=path),self.assertRaises(ValueError):
                e.verify(items)
