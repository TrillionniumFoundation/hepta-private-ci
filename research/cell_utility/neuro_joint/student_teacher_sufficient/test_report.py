from hashlib import sha256
import json
from unittest import TestCase

from . import bench as b


class Report(TestCase):
    def test_storage(self):
        v = json.loads((b.HERE/"results.json").read_bytes())
        self.assertEqual(v["files"],{k:sha256((b.HERE/k).read_bytes()).hexdigest() for k in b.FILES})
        self.assertTrue(v["full_match"] and v["cleared"])
        self.assertEqual(v["training"],dict(accepted=299,refused_failure=73,turns=4420,
                                           packets=59,wire_bytes=194877))
        self.assertEqual(len(v["versions"]),40)
        self.assertEqual(sum(r["contacts"] for r in v["versions"]),110)
        self.assertEqual(sum(vv["verified"] for vv in v["recalibration"].values()),362)
        self.assertFalse(any(v["versions"][-1]["stored_compressed"].values()))
        timings = json.loads((b.HERE/"runtime.json").read_bytes())
        for name,stats in v["storage"].items():
            self.assertGreater(stats["compressed"],0)
            memory = timings["traced_bytes"][name]
            self.assertGreaterEqual(memory["peak"],memory["retained"])
        for record in timings["times"].values():
            for measure in record.values():
                self.assertEqual(len(measure["rounds"]),3)
                self.assertEqual(sorted(measure["rounds"])[1],measure["median"])
