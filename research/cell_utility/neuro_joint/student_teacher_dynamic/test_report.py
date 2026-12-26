from hashlib import sha256
import json
from unittest import TestCase

from . import bench as b


class Observed(TestCase):
    def test_versions(self):
        data = json.loads((b.HERE/"results.json").read_bytes())
        self.assertEqual(data["files"],{k:sha256((b.HERE/k).read_bytes()).hexdigest() for k in b.FILES})
        self.assertEqual(data["disagreement"],0)
        self.assertEqual(data["turn_checks"],216800)
        self.assertEqual(data["trial_checks"],15840)
        self.assertTrue(data["cleared"])
        ops = list(b.schedule(list(range(20))))
        active,total,contacts,retries = set(),0,0,0
        self.assertEqual(len(data["versions"]),40)
        for epoch,((op,i),v) in enumerate(zip(ops,data["versions"],strict=True),1):
            (active.add if op=="join" else active.remove)(i)
            total += len(active)
            contacts += v["requests"]
            retries += int(v["offline"])
            self.assertEqual((v["operation"],v["epoch"],v["active"],v["turns"]),(op,epoch,len(active),5420))
        self.assertEqual((data["versions"][-1]["net"],data["versions"][-1]["proposed"]),(0,0))
        self.assertGreater(retries,0)
        events = data["activities"]
        self.assertEqual((events["opened"],events["accepted"],events["failed"],events["turns"]),(20,299,73,4420))
        self.assertEqual(events["checks"],total)
        self.assertEqual(events["edited"]+events["opened"],contacts)
        self.assertEqual(events["reuse"]+contacts,total)
        traffic = data["pipe"]
        self.assertEqual(traffic["process"]["requests"],21)
        self.assertEqual(traffic["retry"]["requests"],retries)
        self.assertEqual(traffic["predictions"]["requests"],40)
        self.assertEqual(traffic["calibration"]["requests"],contacts)
        wire = data["calibration_bytes"]
        self.assertEqual(wire["incremental"],traffic["calibration"]["sent"]+traffic["calibration"]["received"])
        self.assertGreaterEqual(wire["all"],wire["literal"])
        self.assertGreaterEqual(wire["literal"],wire["public"])
