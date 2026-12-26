from fractions import Fraction as F
import json
from unittest import TestCase
from ..direct_flight_socket.protocol import ACK,HEADER
from .run import HERE,BASIS,PRIOR,lock,digest,CLOCK
from .prefix import value,RESOLUTION


class Recheck(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = json.loads((HERE/"results.json").read_bytes())

    def test_risk(self):
        result = self.summary
        verified = json.loads((BASIS/"results.json").read_bytes())
        core = json.loads((PRIOR/"results.json").read_bytes())
        self.assertEqual((result["source"],result["prior"]),(lock(),digest(verified)))
        self.assertEqual(result["wire"]["sunk"],HEADER.size+8)
        self.assertEqual(result["wire"]["lost_after_send"],HEADER.size+ACK.size+16)
        for origin,entries in result["tables"].items():
            for name,goals in entries.items():
                for target,row in goals.items():
                    raw = core["tables"][origin]["transfer"][name]["targets"][target]
                    n = core["tables"][target]["terms"][0]
                    base = F(raw["common"])+2*n
                    stats = row["warm"]
                    net = F(stats["minimum"])
                    self.assertEqual(net,F(raw["min_full"])+2*n)
                    self.assertEqual(F(row["vs_no_single"]),net-base)
                    self.assertEqual(F(stats["grid"]["0"]),net)
                    a,b = map(F,stats["independent"])
                    prefix = tuple(map(F,row["binding_prefix"]))
                    self.assertEqual(prefix[0],0)
                    self.assertEqual(prefix[-1],base+F(raw["increment"][stats["binding"]]))
                    if net>0:
                        self.assertEqual(b-a,F(1,RESOLUTION))
                        self.assertGreater(value(prefix,55,a),0)
                        self.assertLessEqual(value(prefix,55,b),0)
                        self.assertEqual(F(stats["shared"]),net/(net+55))
                        self.assertLessEqual(F(row["lost_after_echo"][0]),a)
                    else:
                        self.assertEqual((a,b),(0,0))
                    for fee in row["rollout"].values():
                        if fee["uses"] is None:
                            self.assertLessEqual(net,0)
                        else:
                            t = fee["uses"]
                            self.assertTrue((t-1)*net<=fee["attached"]<t*net)

    def test_receipts(self):
        for i,name in enumerate(("time.json","time_repeat.json")):
            timing = json.loads((HERE/name).read_bytes())
            self.assertEqual(timing["order"],str(i))
            self.assertEqual(timing["labels"],list(CLOCK))
            for key,record in self.summary["wire"]["measured"].items():
                tx = record["wire"]
                self.assertEqual(tx[1::2],[1,1])
                if key.startswith("public"):
                    self.assertEqual(tx,[HEADER.size,1,ACK.size,1])
                sample = timing["modes"][key]
                self.assertEqual(sample["elapsed"]["samples"],record["cases"])
                self.assertGreaterEqual(min(sample["reads"]["sum"]),record["cases"])
                rc,pc,one,all_ids,lookup = sample["elapsed"]["sum"][2:]
                self.assertTrue(rc>=one>0 and pc>=all_ids+lookup>0)
