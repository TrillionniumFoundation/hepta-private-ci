"""Independent panel and decision checks with locked source-only model choices."""
from hashlib import sha256
import json
import unittest

import numpy as np

from . import evidence as e,candidate as c


class TransferTest(unittest.TestCase):
    def test_task_bootstrap(self):
        eps=[dict(features=[[0]*64]*4) for _ in range(3)]
        y=np.array([0,1,1,1]*3)
        ids=np.repeat(["a","b","c"],4)
        with self.assertRaises(ArithmeticError):
            e.Panel((eps,y,ids),{"a"})
        panel=e.Panel((eps,y,ids),{"not-used"})
        first=np.ones(12)
        second=np.full(12,-1.)
        for idx,value in enumerate((.5,0.,.5)):
            draws=panel.paired(first,second,idx)
            self.assertEqual(len(draws),4000)
            np.testing.assert_array_equal(draws,np.full(4000,value))

    def test_locked_evidence(self):
        path=e.HERE/"results.json"
        if not path.is_file():
            self.skipTest("transfer report absent")
        data=json.loads(path.read_bytes())
        lock=json.loads((e.HERE/"lock.json").read_bytes())
        self.assertEqual(set(data["panels"]),set(e.TAGS))
        self.assertEqual(set(data["trials"]),set(lock["discovery"]))
        self.assertEqual(data["panels"]["o4"],dict(steps=8070,tasks=114))
        self.assertEqual(data["panels"]["gpt"],dict(steps=7785,tasks=114))
        for f,h in data["sources"].items():
            self.assertEqual(h,sha256((e.HERE/f).read_bytes()).hexdigest())
        charged=0
        decisions=[]
        for name,rows in data["trials"].items():
            for i,(record,locked) in enumerate(zip(rows,lock["discovery"][name],strict=True)):
                self.assertEqual((record["choice"],record["tasks"]),(locked["choice"],locked["tasks"]))
                self.assertEqual(set(record["rates"]),set(e.FIXED+e.GATES))
                if record["choice"] in c.CONTROL:
                    self.assertEqual(record["rates"]["selected"],record["rates"][record["choice"]])
                for k,v in locked["timing"].items():
                    self.assertEqual(record["times"]["charged"][k],record["times"]["selected"][k]+v)
                for group,control in e.MATCHES:
                    tags=("airline","retail") if group=="source" else ("o4","gpt")
                    a,b=[np.asarray([record["rates"][j][t] for t in tags]) for j in ("selected",control)]
                    gain=record["comparison"][control]
                    self.assertEqual(gain["minimum_difference"],float(a.min()-b.min()))
                    self.assertEqual(gain["min_gap"],float((a-b).min()))
                self.assertEqual(record["passes"],record["comparison"]["bp"]["min_gap"]>=-.01)
                if i:
                    decisions.append(record)
                    charged+=record["times"]["charged"]["wall_ms"]
        self.assertEqual(len(decisions),12)
        self.assertAlmostEqual(data["totals"]["charged"]["wall_ms"],charged)
        self.assertEqual(data["meets"],sum(r["passes"] for r in decisions))
        faster=all(data["totals"]["charged"][k]<data["totals"]["bp"][k] for k in ("wall_ms","cpu_ms"))
        self.assertEqual(data["passes"],data["meets"]==12 and faster)
        for ref,report in data["worst"].items():
            self.assertEqual(report["gap"],min(r["comparison"][ref]["min_gap"] for r in decisions))
            self.assertIn(report["metric"],c.METRICS)
            self.assertTrue(report["interval"][0]<=report["interval"][1])
