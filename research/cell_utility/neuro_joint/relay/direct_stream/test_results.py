from hashlib import sha256
import json
from unittest import TestCase

from ..direct_shards.wire import N
from ..direct_socket.wire import ACK,BILL,METHODS,REPEATS,TERMINAL
from ..direct_socket.worker import STATS
from ..transport.frames import HEADER
from .protocol import CONFIG,ROUND,SCHEDULE,WAVES,allocate
from .report import HERE,costs,quality,report


def load(name):
    return json.loads((HERE/name).read_text())


class Evidence(TestCase):
    def test_bills(self):
        data = load("results.json")
        reference = load("frozen.json")
        self.assertEqual(data["source"],load("source.json"))
        self.assertEqual(data["source"],reference["source"])
        self.assertEqual(data["frozen"],sha256((HERE/"frozen.json").read_bytes()).hexdigest())
        for key,h in data["source"]["code"].items():
            self.assertEqual(h,sha256((HERE/key).read_bytes()).hexdigest())
        self.assertEqual(data["versions"],12*WAVES*len(METHODS)*(REPEATS+1))
        self.assertEqual(set(data["panels"]),set(reference["panels"]))
        for key,p in data["panels"].items():
            self.assertEqual(p["usage"]["inline"],p["usage"]["c"])
            balance = 0
            for j,v in enumerate(p["waves"]):
                frozen = reference["panels"][key]["waves"][j]
                self.assertEqual(v["bill"],frozen["bill"])
                self.assertEqual(v["bill"],allocate(balance,v["bill"]["credit"]))
                balance = v["bill"]["balance"]
                count = v["bill"]["count"]
                terminal = TERMINAL if count else 0
                self.assertEqual(v["by_operation"][str(ACK)],terminal)
                self.assertEqual(sum(v["by_operation"].values()),ROUND*count+terminal)
                frames = v["frames"]
                self.assertEqual(frames["training"],ROUND*count)
                self.assertEqual(frames["terminal"],terminal)
                self.assertEqual(frames["confirmation"],HEADER.size+1)
                self.assertEqual(frames["configuration"],CONFIG.size*8)
                self.assertEqual(frames["answers"],8*HEADER.size+8*frozen["rows"])
                self.assertEqual(frames["schedule"],SCHEDULE)
                body = STATS.size+count+4*N*(count+1)
                self.assertEqual(frames["audit"],8*(2*HEADER.size+body)+14*(BILL.size+32))
                self.assertEqual(frames["total"],sum(t for op,t in frames.items() if op!="total"))
                self.assertEqual(p["usage"]["inline"][j]["forward"],count*24)
                self.assertEqual(p["usage"]["inline"][j]["backward"],count*8)
                self.assertFalse(any(p["usage"]["integer"][j].values()))
        totals = costs(data)
        self.assertEqual((totals["steps"],totals["final_steps"]),(54,15))
        self.assertEqual(totals["end_balance"],totals["credit"]-totals["charged"])

    def test_scores(self):
        data = load("frozen.json")
        for key,p in data["panels"].items():
            waves = p["waves"]
            self.assertEqual(len(waves),WAVES)
            self.assertEqual(waves[0]["scores"]["distributed"],waves[0]["scores"]["flat"])
            self.assertEqual(waves[-1]["prefix"],p["all"]["rows"])
            for subset,parts in (("all",waves),("later",waves[1:])):
                scores = p[subset]["scores"]
                tasks = sum(v["tasks"] for v in parts)
                self.assertEqual(tasks,p[subset]["tasks"])
                self.assertEqual(p[subset]["rows"],sum(v["rows"] for v in parts))
                for name,record in scores.items():
                    for metric,value in record.items():
                        total = sum(w["tasks"]*w["scores"][name][metric] for w in parts)
                        self.assertAlmostEqual(value,total/tasks,places=12)
            other = data["panels"][key.split("_")[0]+"_"+key.split("_")[1]+"_reverse"]
            if key.endswith("forward"):
                for wave,rev in zip(waves,other["waves"][::-1],strict=True):
                    self.assertEqual(wave["bill"]["credit"],rev["bill"]["credit"])
                    self.assertEqual(wave["rows"],rev["rows"])
        later = quality(data)["both"]["later"]
        self.assertAlmostEqual(later["distributed"][0],.19729528278779707)
        self.assertEqual((later["rate"][-1],later["central"][-1]),(12,0))

    def test_clocks(self):
        data = load("results.json")
        for filename in ("timing.json","timing_repeat.json"):
            clock = load(filename)
            self.assertEqual(set(clock["panels"]),set(data["panels"]))
            for key,p in clock["panels"].items():
                self.assertEqual(set(p["runs"]),set(METHODS))
                for mode,runs in p["runs"].items():
                    self.assertEqual(len(runs),REPEATS+1)
                    for run in runs:
                        self.assertEqual(len(run),WAVES)
                        for j,r in enumerate(run):
                            count = data["panels"][key]["waves"][j]["bill"]["count"]
                            self.assertEqual(len(r["workers"]),8)
                            self.assertEqual(r["confirmed"],r["predicted"]+r["credit"]+r["update"])
                            self.assertEqual(r["update"],r["feedback"]+r["wait_update"])
                            self.assertEqual(r["total"],r["confirmed"]+r["audit"]+r["verify"])
                            for w in r["workers"]:
                                self.assertGreater(w["training_cpu"],0)
                                self.assertEqual(w["kernel"]>0,mode!="integer" and count>0)
            summary = report(clock)
            self.assertGreater(summary["total"],summary["projection"]+summary["reference"])
