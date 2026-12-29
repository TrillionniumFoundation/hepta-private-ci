from copy import deepcopy
import json
from pathlib import Path
import unittest

import durable_review as audit


class TestReplay(unittest.TestCase):
    def setUp(self):
        self.raw=json.loads((Path(__file__).resolve().parent/"actual.json").read_bytes())

    def test_measured(self):
        report=audit.review(self.raw)
        self.assertEqual(report["count"],12)
        self.assertEqual(report["successful"],dict(dense_macs=4374528,neural_calls=240,
                                                   events=192,output_bytes=192))
        self.assertEqual(report["interrupted"]["neural_calls"],20)

    def test_inconsistent(self):
        for change in ("recovered","charged","snapshot"):
            bad=deepcopy(self.raw)
            case=bad["entries"][-1]
            if change=="recovered":
                case["recovered"]="0"*64
            elif change=="charged":
                case["charged"]["events"]-=1
            else:
                case["snapshot"]=0
            with self.assertRaises(ValueError):
                audit.review(bad)

    def test_pending_not_free(self):
        for mode in audit.MODES:
            bad=deepcopy(self.raw)
            bad["errors"][mode]["retained_charge"]["neural_calls"]-=1
            with self.assertRaises(ValueError):
                audit.review(bad)
            bad=deepcopy(self.raw)
            bad["errors"][mode]["committed"]+=1
            with self.assertRaises(ValueError):
                audit.review(bad)


if __name__=="__main__":
    unittest.main()
