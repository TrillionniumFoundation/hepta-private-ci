import json
from hashlib import sha256
from unittest import TestCase

from . import bench as b


class Totals(TestCase):
    def test_against_raw_rule(self):
        data = json.loads((b.HERE/"results.json").read_bytes())
        self.assertEqual(data["files"],{k:sha256((b.HERE/k).read_bytes()).hexdigest() for k in b.FILES})
        self.assertEqual(data["approvals"],20)
        self.assertEqual(data["fold_sets"],211)
        self.assertEqual(data["optional_disclosure"]["rows"],4420)
        self.assertEqual(data["proof"]["largest_minimum_size"],3)
        self.assertEqual(data["validation"]["views"],2000)
        table = data["protocols"]
        self.assertEqual(table["all"]["bytes"],352257)
        self.assertEqual(table["all"]["rows_recomputed"],4420*19)
        self.assertEqual(table["rule"]["bytes"],88786)
        self.assertEqual(table["rule"]["contacts"],86)
        for metric in ("contacts","bytes","rows_recomputed","branches_with_contact"):
            values = [table[k][metric] for k in b.MODES]
            self.assertEqual(values,sorted(values,reverse=True))
        for stats in table.values():
            self.assertEqual(stats.get("reused",0)+stats["contacts"],380)
            self.assertEqual(stats["group_changed"],78)
        saved = table["universal"]["bytes"]-table["private"]["bytes"]
        self.assertEqual(saved-data["optional_disclosure"]["bytes"],data["optional_net_saved_over_20"])
