"""Compare original native runs, independently transcribed summary and full JS enumeration."""
from hashlib import sha256
import json
from statistics import median
import unittest

from prefix import HERE
from terminal_exhaust import counts


def record(key):
    return json.loads((HERE/(key+".json")).read_text())


class OriginalMeasurement(unittest.TestCase):
    def test_profiles(self):
        summary = record("terminal_observed")
        runs = [record("terminal_profile"+str(i)) for i in (1, 2)]
        for run,approx in zip(runs,summary["observed_median_ms_rounded"],strict=True):
            for key,value in run["code"].items():
                self.assertEqual(sha256((HERE/key).read_bytes()).hexdigest(),value)
            self.assertEqual(run["rejects"],summary["comparisons_each_run"]["refused"])
            self.assertEqual(sum(run[k]["records"] for k in approx),482647)
            ns = run.pop("ns")
            for name in approx:
                for key,value in zip(["original","loads","threshold","cpp"],approx[name],strict=True):
                    a = ns[name][key]
                    self.assertEqual(len(a["samples"]),16)
                    self.assertEqual(median(a["samples"]),a["median"])
                    self.assertAlmostEqual(a["median"]/1e6,value,delta=0.000051)
        self.assertEqual(*runs)

    def test_grid(self):
        observed = record("terminal_observed")
        s = observed["native_grid"]
        j = record("terminal_compare")
        n = record("terminal_exhaust")
        for key,value in n["code"].items():
            self.assertEqual(sha256((HERE/key).read_bytes()).hexdigest(),value)
        for key in ("artifact_bytes","artifact_sha256","compiler_wire_sha256","object_sha256"):
            self.assertEqual(n["hia"][key],observed[key])
        self.assertEqual(record("terminal_profile1")["compiler"]["threshold"],dict(n["hia"],source=observed["hia_source_sha256"]))
        self.assertEqual(n["total"],s["total"])
        self.assertEqual(n["total"],j["mask_decisions"])
        self.assertEqual(n["by_mask"],j["by_mask"])
        self.assertEqual(n["by_mask"],s["by_mask"])
        self.assertEqual(sum(n["ns"]),s["comparison_elapsed_ns"])
        end = 0
        for (lo,hi,out),dt in zip(n["ranges"],n["ns"],strict=True):
            self.assertEqual(lo,end)
            self.assertTrue(hi>lo and dt>0)
            self.assertEqual(out,counts(lo,hi))
            end = hi
        self.assertEqual(end,s["offsets"])
        self.assertEqual(sum(n["by_mask"],[]),counts(0,end))
