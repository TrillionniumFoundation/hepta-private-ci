from hashlib import sha256
import json
from unittest import TestCase

from ..direct_lexical.wire import width
from ..direct_shrink.schedule import FIELDS
from ..direct_socket.wire import TERMINAL
from ..direct_stream.protocol import SCHEDULE
from ..transport.frames import HEADER
from .exchange import MODES,REGIMES
from .lock import HERE
from .project import EXTRA,REPLY
from .report import costs,quality,times


def read(name):
    return json.loads((HERE/name).read_text())


def verify(test,data,prior):
    test.assertEqual(data["fields"],list(FIELDS))
    test.assertEqual(set(data["panels"]),set(prior["panels"]))
    for key,p in data["panels"].items():
        for regime in REGIMES:
            test.assertEqual(len(p[regime]),8)
            for i,case in enumerate(p[regime]):
                ledger,bill,steps = case["ledger"],case["cost"],case["events"]
                actual = virtual = active = 0
                test.assertEqual(len(ledger),4)
                for j,r in enumerate(ledger):
                    credit,request,charged,rest,shadow,take,pending,barrier,own = r
                    test.assertEqual(take,int(virtual+credit>=barrier))
                    test.assertEqual(charged,request if take else SCHEDULE)
                    test.assertEqual(pending==0,bool(take))
                    test.assertEqual(rest,actual+credit-charged)
                    test.assertEqual(shadow,virtual+credit-(barrier if take else SCHEDULE))
                    test.assertTrue(rest>=shadow>=0)
                    test.assertEqual(own,p["original"][i]["ledger"][j][0])
                    if regime=="common":
                        test.assertEqual(credit,min(x["ledger"][j][8] for x in p[regime]))
                        test.assertEqual(barrier,max(x["ledger"][j][1] for x in p[regime]))
                        test.assertEqual(take,p[regime][0]["ledger"][j][5])
                    else:
                        test.assertEqual(credit,own)
                        test.assertEqual(request,barrier)
                    actual,virtual,active = rest,shadow,active+take
                test.assertEqual(sum(bill.values()),sum(r[2] for r in ledger))
                test.assertEqual(bill.get("ack",0),active*TERMINAL)
                if regime=="original":
                    old = prior["panels"][key]["natural"][i]
                    test.assertEqual(ledger,old["ledger"])
                    for subset in ("all","later"):
                        test.assertEqual(case["methods"]["previous"][subset],
                                         old["methods"][data["method"]][subset])
                else:
                    test.assertEqual(set(case["methods"]),set(MODES))
                    test.assertEqual(len(steps),active)
                    test.assertEqual(ledger[0][1],p["original"][i]["ledger"][0][1]+EXTRA)
                    test.assertEqual(bill.get("direction",0),active*7*(HEADER.size+width(4)))
                    test.assertEqual(bill.get("reply",0),active*7*(HEADER.size+REPLY.size))
                    test.assertEqual(bill.get("final",0),active*7*(HEADER.size+23))
                    for v in steps:
                        test.assertLessEqual(v["lo"],v["joint"])
                        test.assertLessEqual(v["joint"],v["hi"])
                        test.assertEqual(v["take"],v["valid"] and v["hi"]<0)
                        test.assertEqual(v["guard"],v["joint"] if v["take"] else 0)
                        test.assertFalse(v["harm"])
                        test.assertLessEqual(v["guard"],0)
                        test.assertEqual(v["missed"],v["joint"]<0 and not v["take"])
                        test.assertLessEqual(v["minimum"],min(0,v["joint"],v["fixed"])+1.e-7)
                for record in case["methods"].values():
                    for values in record.values():
                        for metrics in values.values():
                            test.assertTrue(all(0<=x<=1 for x in metrics.values()))
    for regime in REGIMES:
        bill = costs(data["panels"].values(),regime)
        test.assertEqual(bill["active"]+bill["stale"],384)
        test.assertEqual(bill["balance"]+bill["spent"],bill["credit"])
        test.assertEqual(bill["spent"],sum(bill[k] for k in ("upload","direction","reply","final","ack","schedule")))
        if regime!="original":
            test.assertEqual(len(quality(data["panels"].values(),regime)["guard"]["roots"]),8)


def clocks(test,clock,results):
    test.assertEqual(set(clock["panels"]),set(results["panels"]))
    for k,regimes in clock["panels"].items():
        test.assertEqual(set(regimes),set(REGIMES))
        for regime,group in regimes.items():
            test.assertEqual(len(group["roots"]),8)
            for i,r in enumerate(group["roots"]):
                test.assertEqual(set(r["methods"]),set(results["panels"][k][regime][i]["methods"]))
                for t in r["methods"].values():
                    test.assertGreater(t["predict"],0)
                    test.assertGreater(t["edit"],0)
    test.assertGreater(times(clock,"natural","guard")["solve"],0)


class Records(TestCase):
    def test_records(self):
        data = read("results.json")
        self.assertEqual(data["source"],read("source.json"))
        for k,h in data["source"]["code"].items():
            self.assertEqual(h,sha256((HERE/k).read_bytes()).hexdigest())
        self.assertEqual(data["method"],"diagonal")
        verify(self,data,read("../direct_shrink/results.json"))

    def test_clocks(self):
        data = read("results.json")
        for name in ("timing.json","timing_repeat.json"):
            clocks(self,read(name),data)
