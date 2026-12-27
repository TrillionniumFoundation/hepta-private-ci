import json
from fractions import Fraction as F
from hashlib import sha256
from unittest import TestCase
from .run import HERE,lock
from .schedule import VIEWS,PRIORS,POLICIES,MIX,MAIN
from .evaluate import SCOPES,BYTE,READ,UNIT,CHARGES


class TestResults(TestCase):
    def setUp(self):
        selected = (HERE/"selection.json").read_bytes()
        item = json.loads(selected)
        self.assertEqual(item["source"],lock())
        self.panels = item["choice"]["panels"]
        result = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(result["selection"],sha256(selected).hexdigest())
        self.data = result["evaluation"]
        self.scenarios = self.data["scenarios"]
        self.assertEqual(len(self.scenarios),8)
        self.assertEqual(self.data["audit_calls"],22208)

    def test_clock(self):
        for panel in self.panels.values():
            arms = panel["contracts"]
            self.assertEqual(len(arms),len(PRIORS)*len(POLICIES))
            for k,plan in arms.items():
                special = k.split("/")[1] in ("local","full")
                bits = 0 if special else 7*(12+(panel["epochs"]+7)//8)
                self.assertEqual(bits,plan["output"])
                self.assertEqual(plan["wire"],644*len(plan["boundaries"]))
                self.assertEqual(plan["input"]==0,special)
            for prior in PRIORS:
                def get(policy):
                    return arms[prior+"/"+policy]
                for v in VIEWS:
                    short,full = get("changed"),get("full")
                    for field in ("shared","harm"):
                        self.assertEqual(short["effects"][v][field],full["effects"][v][field])
                    thresholds = [x["effects"][v]["threshold"] for x in (short,full)]
                    if thresholds[0] is None:
                        self.assertIsNone(thresholds[1])
                    else:
                        self.assertLessEqual(F(*thresholds[0]),F(*thresholds[1]))
                    self.assertLessEqual(short["wire"],full["wire"])
                    for a in MIX:
                        def score(plan):
                            d = plan["effects"][v]
                            return a*F(*d["shared"])-(2-a)*F(*d["harm"])-2*F(plan["wire"],100000)
                        winner = get(f"{v}{a}")
                        self.assertEqual(score(winner),max(score(get(k)) for k in POLICIES))
                        if a==0:
                            self.assertEqual(winner["wire"],0)

    def test_bills(self):
        ok = True
        for name,item in self.scenarios.items():
            order,which = name.split("/")
            parts = [self.panels[order+"/"+s] for s in SCOPES[which]]
            acquired = item["paid"]
            self.assertEqual(acquired,sum(v["calls"] for v in parts))
            for tag,arm in item["arms"].items():
                plans = [p["contracts"][tag] for p in parts]
                control = item["arms"][tag.split("/")[0]+"/local"]
                self.assertEqual(arm["wire"],sum(z["wire"] for z in plans))
                self.assertEqual(arm["setup"]["cold"],sum(z["input"]+z["output"] for z in plans))
                for v,x in arm["views"].items():
                    check = control["views"][v]
                    self.assertEqual(x["local"],check["loss"]-x["loss"]-arm["wire"]*BYTE)
                    self.assertEqual(x["local"],sum(x["cell"])-arm["wire"]*BYTE)
                    self.assertEqual(x["net"],[v+x["local"] for v in check["net"]])
                    self.assertEqual(x["census"],x["net"][0]-len(parts)*2000*READ)
                    self.assertEqual(x["fill"],x["net"][0]-(item["events"]-acquired)*READ if v=="all" else None)
                    g,h = F(*x["shared"]),F(*x["harm"])
                    for j in CHARGES:
                        root = x["cutoff"][j]
                        if root is None:
                            self.assertEqual(g+h,0)
                        else:
                            threshold = F(*root)
                            fee = F(arm["wire"]+arm["setup"][j],100000)
                            self.assertEqual(threshold*(g+h)-h,fee)
            ok = ok and item["arms"][MAIN]["success"]["cold"]
        self.assertEqual(ok,self.data["success"])
