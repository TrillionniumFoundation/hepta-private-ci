import json
from hashlib import sha256
from unittest import TestCase

from . import bench as b


class Report(TestCase):
    def test_transitions(self):
        records = json.loads((b.HERE/"results.json").read_bytes())
        self.assertEqual(records["files"],{k:sha256((b.HERE/k).read_bytes()).hexdigest() for k in b.FILES})
        self.assertEqual((records["fold_sets"],records["turn_checks"],records["candidate_checks"]),(358,216800,198))
        self.assertTrue(records["cleared"])
        base = json.loads((b.sim.HERE/"results.json").read_bytes())
        self.assertEqual(base["activities"],records["training"])
        self.assertEqual(records["pipe"]["calibration"],base["pipe"]["calibration"])
        self.assertEqual(records["pipe"]["publication"]["sent"],records["publication"]["sent"])
        self.assertEqual(records["pipe"]["retry"]["requests"],1)
        self.assertEqual(records["publication"]["eligible"],19)
        self.assertEqual(len(records["versions"]),40)
        for before,after in zip(base["versions"],records["versions"],strict=True):
            for key in ("epoch","operation","active","requests","turns","net"):
                self.assertEqual(before[key],after[key])
            expected = {8:"undelivered",11:"restart",16:"lost_receipt"}.get(after["epoch"])
            self.assertEqual(after["publication_fault"],expected)
            options = after["costs"]
            if after["operation"]=="withdraw" or after["epoch"]==1:
                self.assertEqual(set(options),set(b.codec.FULL))
            if expected=="undelivered":
                options = {k:v for k,v in options.items() if k in b.codec.FULL}
            self.assertEqual(options[after["kind"]],min(options.values()))

    def test_costs(self):
        data = json.loads((b.HERE/"runtime.json").read_bytes())
        self.assertEqual(len(data["versions"]),40)
        self.assertTrue(all(data["wall_ms"][k]>0 for k in (
            "device_training","device_calibration","table_update","coordinator_queries",
            "publication","consumer_score","viewer_restart","independent_checks")))
