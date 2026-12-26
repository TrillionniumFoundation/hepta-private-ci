from hashlib import sha256
import json
from unittest import TestCase

from ..direct_bids.bids import PRIMARY
from ..direct_process.protocol import BILL,STATS
from ..direct_projection.rectangles import REPEATS
from ..direct_shards.wire import N
from ..direct_stream.protocol import CONFIG,SCHEDULE,WAVES
from ..transport.frames import HEADER
from .lock import HERE
from .stream import ARMS,EXTRA,ROOT


def read(name):
    return json.loads((HERE/name).read_text())


class Archive(TestCase):
    def test_binding(self):
        data = read("results.json")
        source = read("source.json")
        self.assertEqual(data["source"],source)
        for k,h in source["code"].items():
            self.assertEqual(h,sha256((HERE/k).read_bytes()).hexdigest())
        self.assertEqual(data["versions"],12*8*WAVES*len(ARMS)*(REPEATS+1))
        self.assertEqual(data["handshake"],dict(launch=8*HEADER.size,shutdown=16*HEADER.size))
        self.assertEqual(data["repeats"],REPEATS)

    def test_ledger(self):
        panels = read("results.json")["panels"]
        prior = read("../direct_bids/results.json")["panels"]
        self.assertEqual(set(panels),set(prior))
        self.assertEqual(len(panels),12)
        audit = 14*BILL.size+8*(2*HEADER.size+EXTRA.size+STATS.size+16*N)+ROOT.size
        for key,group in panels.items():
            self.assertEqual(len(group),8)
            for i,case in enumerate(group):
                self.assertEqual(len(bytes.fromhex(case["digest"])),32)
                work = case["usage"]
                self.assertEqual(work["forward"],8*WAVES)
                self.assertEqual(work["backward"],8*WAVES)
                self.assertEqual(work["forward_fallback"]+work["backward_fallback"],0)
                for name,mode in (("client","client"),("peer",PRIMARY)):
                    entry = case["evidence"][name]
                    ledger = prior[key][mode][i]["ledger"]
                    self.assertTrue(all(r["take"] for r in ledger))
                    self.assertEqual(entry["balance"],ledger[-1]["balance"])
                    traffic = entry["frames"]
                    self.assertEqual(traffic["audit"],WAVES*audit)
                    self.assertEqual(traffic["training"],sum(r["charged"] for r in ledger))
                    self.assertEqual(traffic["configuration"],WAVES*8*CONFIG.size)
                    self.assertEqual(traffic["confirmation"],WAVES*(HEADER.size+1))
                    self.assertEqual(sum(traffic.values()),2*traffic["total"])
                a,b = (case["evidence"][m]["frames"] for m in ("client","peer"))
                for k in a:
                    self.assertEqual(a[k]-b[k],WAVES*SCHEDULE if k in ("training","total") else 0)

    def test_timing(self):
        data = read("results.json")
        for path in ("timing.json","timing_repeat.json"):
            timing = read(path)
            self.assertEqual(set(timing["panels"]),set(data["panels"]))
            for p in timing["panels"].values():
                self.assertEqual(len(p["roots"]),8)
                for r in p["roots"]:
                    self.assertEqual(set(r),{"_".join(k) for k in ARMS})
                    for key,records in r.items():
                        self.assertEqual(len(records),REPEATS)
                        for item in records:
                            local = key.startswith("peer")
                            a,b = item["client"],item["workers"]
                            self.assertEqual(a["predicted"],a["pack"]+a["features"]+a["wait_predictions"])
                            self.assertEqual(a["update"],a["feedback"]+a["wait_update"])
                            self.assertEqual(a["confirmed"],a["predicted"]+a["credit"]+a["quote"]+a["update"])
                            self.assertEqual(a["total"],a["confirmed"]+a["audit"]+a["verify"])
                            self.assertEqual(a["credit"]==0,local)
                            self.assertEqual(b["quote"]>0,local)
                            self.assertEqual(b["quote_cpu"]>0,local)
                            self.assertLessEqual(b["quote_peak"],b["quote"])
                            self.assertEqual(b["cpu_inclusive"],b["training_cpu"]+b["quote_cpu"])
                            self.assertTrue(all(v>=0 for v in [*a.values(),*b.values()]))
