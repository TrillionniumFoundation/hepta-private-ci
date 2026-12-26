from hashlib import sha256
import json
from unittest import TestCase

from . import bench as b


class Measurements(TestCase):
    def test_comparison(self):
        report = json.loads((b.HERE/"results.json").read_bytes())
        self.assertEqual(report["files"],{k:sha256((b.HERE/k).read_bytes()).hexdigest() for k in b.FILES})
        self.assertTrue(report["cleared"])
        self.assertEqual(report["fold_sets"],211)
        rows = report["scores"]
        self.assertEqual(rows["reference"],dict(contacts=380,bytes=352257,rows=83980))
        self.assertEqual(rows["full"]["replayed"],23966)
        for name in b.ARMS:
            self.assertEqual(rows[name]["contacts"],86)
            self.assertEqual(rows[name]["unchanged_devices"],294)
            if name!="stale":
                self.assertEqual(rows[name]["wrong_fit"],0)
                self.assertEqual(rows[name]["wrong_groups"],0)
            if name not in ("stale","full"):
                for field in ("bytes","groups","indirect","terms_changed","affected"):
                    self.assertEqual(rows[name][field],rows["sync"][field])
        ordering = ("full","scan","indexed","checkpoint8","checkpoint4","suffix","sync","stale")
        times = [rows[name]["replayed"] for name in ordering]
        self.assertEqual(times,sorted(times,reverse=True))
        cache = report["cache"]
        self.assertEqual(cache["scan"]["checkpoints"],0)
        self.assertEqual(cache["sync"]["checkpoints"],4420-299)
        self.assertEqual(cache["suffix"],cache["sync"])

    def test_runtime(self):
        report = json.loads((b.HERE/"runtime.json").read_bytes())
        for section in ("setup","refresh"):
            for stats in report[section].values():
                for field in ("wall_ms","cpu_ms"):
                    self.assertEqual(len(stats[field]),3)
                    self.assertTrue(all(x>=0 for x in stats[field]))
