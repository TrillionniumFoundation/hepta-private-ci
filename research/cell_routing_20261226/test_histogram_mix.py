"""Check shape, parentage, replay inputs and carried-forward public results."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from histogram_mix import readback,states
from histogram_mix_report import SCOPE,validate
from histogram_worker import SEEDS,SIZE,model,sha

ROOT=Path(__file__).resolve().parent


class Mix(TestCase):
    def setUp(self):
        self.logs=[json.loads((ROOT/f"worker{i}.json").read_bytes()) for i in (0,1)]
        self.rows=json.loads((ROOT/"histogram_mix.json").read_bytes())

    def test_record(self):
        readback(self.logs,SCOPE)
        validate(self.rows)
        report=json.loads((ROOT/"histogram_mix_report.json").read_bytes())
        for name,expected in report["inputs"].items():
            self.assertEqual(sha((ROOT/name).read_bytes()),expected)

    def test_bad_marker(self):
        for node,tag,key,new in [(1,"first","scope","00"),(1,"first","parent",None),
                                 (0,"first","state","a"*64),(0,"feedback","peer",{}),
                                 (0,"feedback","epoch",0),(0,"feedback","seed",32)]:
            logs=deepcopy(self.logs)
            logs[node][tag][key]=new
            with self.assertRaises(ValueError):
                readback(logs,SCOPE)

    def test_no_update_after_ack(self):
        self.logs[0]["feedback"].update(seed=31,epoch=8)
        with self.assertRaisesRegex(ValueError,"overlap"):
            readback(self.logs,SCOPE)

    def test_timestamps_alone_do_not_establish_overlap(self):
        self.logs[0]["feedback"]=None
        with self.assertRaises(ValueError):
            readback(self.logs,SCOPE)

    def test_wrong_sequence_or_step(self):
        for key,val in [("seed",7),("steps",[])]:
            logs=deepcopy(self.logs)
            logs[1]["records"][0][key]=val
            with self.assertRaises(ValueError):
                readback(logs,SCOPE)
        self.logs[1]["records"][10]["steps"][1]["ns"]=0
        with self.assertRaises(ValueError):
            readback(self.logs,SCOPE)

    def test_weights(self):
        raw=b"".join(model(i) for i in SEEDS)
        with TemporaryDirectory() as td:
            p=Path(td)/"weights"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"file"):
                states(self.logs[1],p)
            self.logs[1]["weights"]=sha(raw)
            with self.assertRaisesRegex(ValueError,"trained state"):
                states(self.logs[1],p)
            for index,r in enumerate(self.logs[1]["records"]):
                r["steps"][-1]["state"]=sha(raw[index*SIZE:(index+1)*SIZE])
            self.assertEqual(list(states(self.logs[1],p)),list(SEEDS))
            p.write_bytes(raw[:-1])
            self.logs[1]["weights"]=sha(raw[:-1])
            with self.assertRaisesRegex(ValueError,"file"):
                states(self.logs[1],p)

    def test_metrics(self):
        for key,val in [("hits",7277),("loss",float("nan")),("exact",192),("symbols",956)]:
            rows=deepcopy(self.rows)
            rows[3]["quality"]["pool"]["en-US"][key]=val
            with self.assertRaises(ValueError):
                validate(rows)
        self.rows[4]["quality"]["backoff"]["en-US"]["hits"]-=1
        with self.assertRaisesRegex(ValueError,"count predictor"):
            validate(self.rows)
