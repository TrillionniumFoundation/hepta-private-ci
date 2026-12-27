"""Synthetic orderings, fail-stop boundaries, worker ABI and aggregate decision checks."""
from hashlib import sha256
import json
import unittest

import numpy as np

from . import order, worker, study, withdraw


class WindowTest(unittest.TestCase):
    def test_domains_and_whole_tasks(self):
        groups = {str(i): [(i,np.array([0])),(i,np.array([1,1]))] for i in range(103)}
        left = {str(i) for i in range(64)}
        paths = order.orders(groups,left)
        self.assertEqual(paths, order.orders(dict(reversed(list(groups.items()))),left))
        self.assertEqual(set(paths["airline_first"][:64]),left)
        self.assertFalse(set(paths["retail_first"][:39]) & left)
        for label,zero in [("alternate_airline",0),("alternate_retail",1)]:
            self.assertTrue(all((k in left) == (j%2==zero) for j,k in enumerate(paths[label][:78])))
            self.assertTrue(all(k in left for k in paths[label][78:]))
            episodes, y, counts = order.sequence(groups, paths[label])
            self.assertEqual(episodes[::2],episodes[1::2])
            self.assertEqual(counts,[3]*103)
            np.testing.assert_array_equal(y,np.tile([-1.,1.,1.],103))

    def test_retained_rosters(self):
        schedule = list(withdraw.drop_rosters(range(103)))
        self.assertEqual([len(row[0]) for row in schedule],[74,73,66,65,58,57])
        self.assertEqual([len(row[1]) for row in schedule],[15,14,14,13,13,12])
        for j,(live,anchors,removed) in enumerate(schedule):
            self.assertEqual(removed,bool(j%2))
            self.assertEqual(anchors,live[:len(anchors)])
            self.assertEqual(live,list(range((j+1)//2,81-7*(1+j//2))))
        self.assertEqual([worker.rule(k) for k in (58,59,81,82)],["bp","edit","edit","bp"])

    def test_packet_odd_even_alignment(self):
        x = np.arange(6*256,dtype=float).reshape(6,4,64)
        y = np.array([1.,-1.]*3)
        for lengths in ([3,3],[1,2,3]):
            packet = worker.pack(x,y,lengths,7)
            xp,yp,number,revision = worker.unpack(packet)
            self.assertEqual((number,revision),(len(lengths),7))
            for a,b in zip((xp,yp),(x,y),strict=True):
                self.assertTrue(a.flags.aligned and a.flags.c_contiguous)
                np.testing.assert_array_equal(a,b)
            bad = worker.HEADER.pack(b"ORD1",6,len(lengths),0)+packet[worker.HEADER.size:]
            count = worker.HEADER.size
            forged = packet[:count]+bytes(8)+packet[count+8:]
            for raw in (b"",packet[:4],packet[:-1],packet+b"x",b"z"+packet[1:],bad,forged):
                with self.assertRaises(ArithmeticError):
                    worker.unpack(raw)
            with self.assertRaises(ArithmeticError):
                worker.pack(x,y,[2,2],7)

    def test_task_reweighting(self):
        example = order.Panel.__new__(order.Panel)
        example.inverse = np.array([0,0,1,1,1,1])
        example.n = np.array([2,4])
        example.labels = np.array([1,0,1,1,0,0])
        example.weights = np.array([[1.,1.],[2.,0.],[0.,2.]])
        example.size = example.weights @ example.n
        example.pos = example.weights @ np.array([1,2])
        results = example.score(np.array([1,-1,1,-1,-1,1]))
        np.testing.assert_allclose(results,[[2/3,1.,.5],[2/3,1.,.5],[.75,1.,.5]])

    def test_clock_comparison(self):
        for wall,cpu in [(1.,2.),(2.,1.),(2.,2.),(1.,3.),(4.,1.)]:
            self.assertFalse(order.faster(dict(wall_ms=wall,cpu_ms=cpu),dict(wall_ms=2.,cpu_ms=2.)))
        self.assertTrue(order.faster(dict(wall_ms=1.,cpu_ms=1.),dict(wall_ms=2.,cpu_ms=2.)))

    def test_against_frozen_decision(self):
        out = study.HERE/"results.json"
        if not out.is_file():
            self.skipTest("real measurements absent")
        data = json.loads(out.read_bytes())
        for path, expected in data["sources"].items():
            self.assertEqual(sha256((study.HERE/path).read_bytes()).hexdigest(), expected, path)
        runs=data["orderings"]
        self.assertEqual(len(runs),8)
        for run in runs.values():
            self.assertEqual(run["rows"][-1],7725)
            self.assertEqual([q["tasks"] for q in run["points"]],order.SIZES)
            times=run["timings"]
            self.assertEqual(run["switch_faster"],order.faster(times["switch"]["total"],times["bp"]["total"]))
            for pos,q in enumerate(run["points"]):
                rates=q["rates"]
                diff=np.array([np.subtract(sheet["edit"],sheet["bp"]) for sheet in rates.values()])
                self.assertEqual(q["quality"],diff.min()>=-.01)
                valid=all(o<=q["target"] for o in q["objectives"])
                self.assertEqual(q["both"],valid)
                faster=order.faster(times["edit"]["steps"][str(pos)],times["bp"]["steps"][str(pos)])
                self.assertEqual(q["joint"],valid and q["quality"] and faster)
            self.assertEqual(run["window"],all(q["joint"] for q in run["points"][4:7]))
            self.assertEqual(run["passes"],run["switch_faster"] and run["window"])
        ordinary=sum(v["passes"] for k,v in runs.items() if k.startswith("hash"))
        stress=sum(v["passes"] for k,v in runs.items() if not k.startswith("hash"))
        self.assertEqual(data["passes"],ordinary==4 and stress>=3)
        self.assertEqual((data["ordinary"],data["stress"]),(ordinary,stress))
        for i,size in enumerate(order.SIZES):
            for flag,total in data["tally"][str(size)].items():
                self.assertEqual(total,sum(v["points"][i][flag] for v in runs.values()))

    def test_recovery_observations(self):
        out = study.HERE/"results.json"
        if not out.is_file():
            self.skipTest("real measurements absent")
        failures=json.loads(out.read_bytes())["withdrawals"]
        self.assertEqual(set(failures),{"hash0","retail_first"})
        for scenario in failures.values():
            for row,(live,anchors,drop) in zip(scenario["records"],withdraw.drop_rosters(range(103)),strict=True):
                self.assertTrue(row["verified"])
                self.assertLess(row["parameter_gap"],1e-7)
                self.assertEqual(row["cut"],"after" if drop else "before")
                self.assertEqual((row["active"],row["anchors"]),(len(live),len(anchors)))
                self.assertEqual(row["method"],worker.rule(len(live)))
                self.assertEqual(row["reached"],row["objective"]<=row["target"])
                packet=worker.HEADER.size+8*len(live)+8*257*row["rows"]
                self.assertEqual(row["bytes"],2*packet+worker.RECEIPT.size+385*8)
                if not drop:
                    self.assertEqual(row["new_edges"],0)
                if not row["different_from_old"]:
                    self.assertEqual(row["stale_training_rows"],0)
                    self.assertFalse(any(x["flips"] for x in row["shortcut"].values()))
            for key,total in scenario["total"].items():
                self.assertEqual(total,sum(r[key] for r in scenario["records"]))
