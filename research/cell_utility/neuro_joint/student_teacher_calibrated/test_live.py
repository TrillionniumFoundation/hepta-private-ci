from hashlib import sha256
import json
import unittest

from . import live as l


class Replays(unittest.TestCase):
    def test_partition(self):
        data = json.loads((l.t.HERE/"results.json").read_bytes())
        for k,h in data["files"].items():
            self.assertEqual(sha256((l.t.HERE/k).read_bytes()).hexdigest(),h)
        for k,row in data["results"].items():
            for field,v in row["all"].items():
                self.assertAlmostEqual(sum(row[z][field] for z in ("before","first","after")),v)
            self.assertAlmostEqual(row["all"]["net"],row["all"]["hit"]-row["all"]["extra"])
            self.assertAlmostEqual(row["all"]["proposed"]-row["all"]["extra"]+row["all"]["missing"],974)
            if k in l.c.ARMS:
                self.assertEqual(row["short"],data["results"]["pooled"]["short"])
            self.assertAlmostEqual(data["results"][l.c.MAIN]["mean"]-row["mean"],data["paired"][k]["delta"])

    def test_chosen(self):
        data = json.loads((l.t.HERE/"results.json").read_bytes())
        for arm in l.c.ARMS:
            self.assertEqual(sum(data["reasons"][arm].values()),5420)
        self.assertEqual(sum(data["chosen"].values()),data["results"][l.c.MAIN]["all"]["switched"])
