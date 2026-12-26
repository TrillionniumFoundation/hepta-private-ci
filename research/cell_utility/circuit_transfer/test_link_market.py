from hashlib import sha256
import json
import unittest

from link_market import MARKET,supported
from link_state import SIZE,STEPS,select
from link_study import HERE,MODES,collect,evaluate


def panel(name,root):
    result={}
    for suffix in ("regular","other"):
        file="market_"+name+"_"+suffix+".json"
        data=(HERE/file).read_bytes()
        if sha256(data).hexdigest()!=root["files"][file]:
            raise ValueError("panel")
        result.update(json.loads(data))
    return result


class TestLinkMarket(unittest.TestCase):
    def test_trace(self):
        d=json.loads((HERE/"market_result.json").read_bytes())
        self.assertEqual(d["plan"],MARKET)
        self.assertEqual(d["availability"],[0]*15+[300]*15)
        for f,pin in d["code"].items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),pin)
        self.assertEqual(len(d["gates"]),4)
        totals=dict.fromkeys(d["costs"],0)
        for name,gate in d["gates"].items():
            outcomes=panel(name,d)
            self.assertEqual(set(outcomes),{"cut","always",*MODES})
            self.assertEqual(gate["metrics"],evaluate(outcomes))
            self.assertEqual(gate["supported"],all(map(supported,
                [d["calibration"]["source"],*outcomes["always"]["parts"]])))
            self.assertEqual(gate["qualified"],gate["supported"] and gate["metrics"]["passed"])
            for kind,record in outcomes.items():
                regenerated=collect(json.loads(json.dumps(record["parts"])))
                self.assertEqual(record,regenerated)
                for key in totals:
                    totals[key]+=record["total"][key]
                for x in record["parts"]:
                    self.assertEqual(x["calls"],x["n"]+x["mandatory"]+x["feedback"])
                    self.assertEqual(x["ok"],x["n"]-x["improvable"]+x["served_hits"])
                    if kind not in MODES:
                        continue
                    self.assertEqual(x["feedback"],x["learned"])
                    self.assertEqual(x["draws"],x["up"]+x["down"])
                    self.assertEqual(x["bytes"],x["pulls"]*SIZE)
                    self.assertEqual(len(x["trace"]),STEPS)
                    self.assertEqual(x["pulls"],sum(len(t[0]) for t in x["trace"]))
                    self.assertEqual(x["estimated"],sum(t[1] for t in x["trace"]))
                    self.assertEqual(x["realized"],sum(t[2] for t in x["trace"]))
                    self.assertEqual((x["realized"]+x["up"]-x["down"])%5,0)
                    self.assertLessEqual(x["improved"],x["actual_queries"]+x["avoided"])
                    self.assertLessEqual(x["lost"],x["avoided"])
                    gains=dict.fromkeys((1,2,3),0)
                    counts=gains.copy()
                    for t,(links,credit,_) in enumerate(x["trace"]):
                        self.assertEqual(list(select(kind,t,gains,counts)),links)
                        if len(links)==1:
                            gains[links[0]]+=credit
                            counts[links[0]]+=1
        self.assertEqual(d["costs"],totals)
        self.assertEqual(d["simulator_calls"],totals["calls"]+d["calibration"]["source"]["calls"])
