import json
from unittest import TestCase

from .game import TOL
from .lock import HERE
from .scoring import gates


class VerifiedCredit(TestCase):
    def test_conservation(self):
        result = json.loads((HERE/"results.json").read_text())
        dev,record,meta = result["dev"],result["online"],result["extra"]
        self.assertEqual(result["gates"],gates(result["prefix_error"],record,dev,meta))
        self.assertEqual(record["orders"]["count"],40320)
        self.assertEqual(record["orders"]["last_nonzero"],0)
        for j,row in enumerate(record["targets"]):
            self.assertLess(abs(sum(row["shapley"])-row["utility"]),TOL)
            self.assertLess(abs(sum(row["ordered"])-row["utility"]),TOL)
            for k in ("ordered","shapley","deletion"):
                self.assertEqual(row[k][j:],[0.]*(8-j))
        self.assertEqual(sum(r["dialogues"] for r in record["targets"]),8204)
        self.assertEqual(dev["overall"]["dialogues"],meta["kept"])
        self.assertEqual(sum(r["dialogues"] for r in dev["strata"].values()),meta["kept"])
        self.assertEqual(meta["raw_dialogues"],meta["kept"]+sum(meta["excluded"].values()))
        self.assertAlmostEqual(sum(r["utility"]*r["dialogues"] for r in dev["strata"].values())/
                               meta["kept"],dev["overall"]["utility"])
        for panel in (record,dev):
            rows = panel["replica"]
            self.assertEqual(rows["original"],rows["identity_merge"])
            for name in ("naive","row_dedup"):
                v = rows[name]["shares"]
                self.assertAlmostEqual(v[0],v[-1])
                self.assertAlmostEqual(v[0]+v[-1],rows[name]["combined"])
            self.assertAlmostEqual(rows["row_dedup"]["utility"],rows["original"]["utility"])
