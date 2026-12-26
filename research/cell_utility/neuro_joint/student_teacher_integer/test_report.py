from hashlib import sha256
import json
from unittest import TestCase

from . import bench as b


class Measured(TestCase):
    def test_per_version(self):
        stats = json.loads((b.HERE/"results.json").read_bytes())
        self.assertEqual(stats["files"],{k:sha256((b.HERE/k).read_bytes()).hexdigest() for k in b.FILES})
        self.assertEqual((stats["fold_sets"],stats["contacts"],stats["discrepancies"]),(358,110,0))
        previous = json.loads((b.HERE/"../student_teacher_dynamic/results.json").read_bytes())
        self.assertEqual(len(stats["versions"]),40)
        for v,old in zip(stats["versions"],previous["versions"],strict=True):
            self.assertEqual([v[k] for k in ("epoch","active","operation","contacts")],
                             [old[k] for k in ("epoch","active","operation","requests")])
            self.assertEqual(v["reused"]+v["contacts"],v["active"])
            self.assertEqual(v["state_bytes"]["full"],v["state_bytes"]["rational"])
            self.assertEqual(v["queries"],4*v["local_states"])
        self.assertEqual(sum(v["update_bytes"] for v in stats["versions"]),194877)
        last = stats["versions"][-1]
        self.assertEqual((last["active"],last["source_states"],last["denominator_bits"]),(0,0,1))

    def test_cpu(self):
        timings = json.loads((b.HERE/"runtime.json").read_bytes())
        self.assertEqual(len(timings["versions"]),40)
        for phase in ("cpu_ms","wall_ms"):
            for data in timings[phase].values():
                self.assertEqual(len(data["totals"]),b.REPEATS)
                self.assertEqual(data["median"]["total"],sorted(data["totals"])[1])
        for i,v in enumerate(timings["versions"],1):
            self.assertEqual(v["epoch"],i)
            self.assertTrue(all(v[name]["cpu_ms"]>=0 for name in b.METHODS))
