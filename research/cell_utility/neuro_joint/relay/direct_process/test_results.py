from hashlib import sha256
import json
from unittest import TestCase

from ..direct_projection.rectangles import METHODS,REPEATS
from ..direct_shards.wire import N
from ..direct_stream.protocol import CONFIG,WAVES
from ..transport.frames import HEADER
from .lock import HERE
from .protocol import BILL,STATS
from .report import billing,paired


def read(name):
    return json.loads((HERE/name).read_text())


class Records(TestCase):
    def test_binding(self):
        data = read("results.json")
        source = read("source.json")
        self.assertEqual(data["source"],source)
        for k,h in source["code"].items():
            self.assertEqual(h,sha256((HERE/k).read_bytes()).hexdigest())
        self.assertEqual(data["versions"],12*8*WAVES*len(METHODS)*(REPEATS+1))
        self.assertEqual(data["repeats"],REPEATS)
        self.assertEqual(data["handshake"],dict(launch=8*HEADER.size,shutdown=16*HEADER.size))

    def test_fees(self):
        data = read("results.json")
        old = read("../direct_schur/results.json")["panels"]
        self.assertEqual(set(data["panels"]),set(old))
        audit = 14*BILL.size+8*(2*HEADER.size+STATS.size+16*N)
        for name,v in data["panels"].items():
            self.assertEqual(len(v),8)
            for root,row in enumerate(v):
                ref = old[name]["natural"][root]
                frames = row["frames"]
                self.assertEqual(frames["training"],sum(ref["cost"].values()))
                self.assertEqual(row["waves"],WAVES)
                self.assertEqual(row["takes"],sum(e["take"] for e in ref["events"]))
                self.assertEqual(row["terminal"],ref["ledger"][-1][2])
                self.assertEqual(len(bytes.fromhex(row["digest"])),32)
                self.assertEqual(frames["audit"],WAVES*audit)
                self.assertEqual(frames["configuration"],8*WAVES*CONFIG.size)
                self.assertEqual(frames["confirmation"],WAVES*(HEADER.size+1))
                self.assertEqual(frames["total"]*2,sum(frames.values()))
                self.assertEqual(frames["answers"],v[0]["frames"]["answers"])
                self.assertEqual(frames["features"],v[0]["frames"]["features"])
                self.assertEqual(frames["feedback"],v[0]["frames"]["feedback"])
                self.assertEqual(row["usage"]["inline"],row["usage"]["c"])
                for method,counts in row["usage"].items():
                    n = 8*WAVES if method in ("inline","c") else 0
                    self.assertEqual(counts["forward"],n)
                    self.assertEqual(counts["backward"],n)
                    self.assertEqual(counts["forward_fallback"]+counts["backward_fallback"],0)
        frames,totals,work = billing(data)
        self.assertEqual(totals["waves"],384)
        self.assertEqual(frames["training"],1432388)
        self.assertEqual(work["c"],work["inline"])

    def test_timing(self):
        data = read("results.json")
        for path in ("timing.json","timing_repeat.json"):
            clock = read(path)
            self.assertEqual(set(clock["panels"]),set(data["panels"]))
            for cases in paired(clock).values():
                self.assertEqual(len(cases),96)
            for panel in clock["panels"].values():
                self.assertEqual(len(panel["roots"]),8)
                for root in panel["roots"]:
                    self.assertEqual(set(root),set(METHODS))
                    for key,runs in root.items():
                        self.assertEqual(len(runs),REPEATS)
                        for r in runs:
                            a,b = r["client"],r["workers"]
                            self.assertEqual(a["predicted"],a["pack"]+a["features"]+a["wait_predictions"])
                            self.assertEqual(a["update"],a["feedback"]+a["wait_update"])
                            self.assertEqual(a["confirmed"],a["predicted"]+a["credit"]+a["quote"]+a["update"])
                            self.assertEqual(a["total"],a["confirmed"]+a["audit"]+a["verify"])
                            self.assertTrue(all(v>=0 for v in [*a.values(),*b.values()]))
                            self.assertGreater(b["training_cpu"],0)
                            self.assertEqual(b["native"]>0,key in ("inline","c"))
                            self.assertGreater(b["project"],b["native"])
