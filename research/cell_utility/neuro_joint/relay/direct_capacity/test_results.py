from collections import Counter
from hashlib import sha256
import json
from unittest import TestCase

from .lock import HERE
from .policy import CAPACITIES,CLOCKED,REPEATS
from .replay import LAYOUTS,SCENARIOS


def charges(root,wave,k):
    groups = {}
    for a,b,*fees in wave["edges"]:
        level = groups.setdefault(a==root,[(Counter(),[]) for _ in range(5)])
        for (incidence,sizes),value in zip(level,fees,strict=True):
            incidence[a] += value
            incidence[b] += value
            sizes.append(k*value)
    return sum(max(*v.values(),*s) for level in groups.values() for v,s in level)


class Results(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_text())
        cls.prior = json.loads((HERE/"../direct_tree/results.json").read_text())["panels"]

    def test_binding(self):
        source = json.loads((HERE/"source.json").read_text())
        self.assertEqual(self.data["source"],source)
        for name,h in source["code"].items():
            self.assertEqual(h,sha256((HERE/name).read_bytes()).hexdigest())
        self.assertEqual(self.data["scenarios"],list(map(list,SCENARIOS)))
        self.assertEqual(self.data["clocked"],list(map(list,CLOCKED)))
        self.assertEqual(self.data["ratios"],list(CAPACITIES))
        self.assertEqual(self.data["repeats"],REPEATS)
        self.assertEqual(set(self.data["panels"]),set(self.prior))

    def test_decisions(self):
        for key,group in self.data["panels"].items():
            for i,records in enumerate(group):
                old = self.prior[key][i]
                routes = [old["routes"][k]["waves"] for k in LAYOUTS]
                initial = {k:[[charges(i,v,k) for v in path] for path in routes] for k in CAPACITIES}
                for p,k in enumerate(CAPACITIES):
                    self.assertEqual(records["thresholds"][p],[a-b for a,b in zip(*initial[k][:2])])
                for (k,b),case in zip(SCENARIOS,records["cells"],strict=True):
                    rows = [[v+k*b*layers for v in path] for path,layers in zip(initial[k],(5,10,5,10))]
                    self.assertEqual(case["fixed"],list(map(sum,rows)))
                    best = list(map(min,zip(*rows[:2])))
                    diff = [a-b0 for a,b0 in zip(*rows[:2])]
                    actions = [0]+[int(v>0) for v in diff[:3]]
                    self.assertEqual(case["mask"],sum(v<<j for j,v in enumerate(actions)))
                    for t,name in enumerate(case["branches"]):
                        self.assertEqual(name=="observed",bool(actions[t]))
                        if name in ("lower","upper"):
                            self.assertEqual(actions[t+1],int(name=="upper"))
                    cost = sum(rows[v][j] for j,v in enumerate(actions))
                    self.assertEqual(case["cost"],cost)
                    self.assertEqual(case["oracle"],sum(best))
                    self.assertEqual(case["bound"],max(0,diff[0])+sum(abs(x-y) for x,y in zip(diff,diff[1:])))
                    self.assertTrue(0<=cost-sum(best)<=case["bound"])
                    fees = [sum(sum(edge[2:]) for edge in routes[v][j]["edges"]) for j,v in enumerate(actions)]
                    self.assertEqual(case["fees"],sum(fees))
                    balance,stop,low = 0,0,None
                    for t,(c,f) in enumerate(zip(old["credits"],fees),1):
                        balance += c-f
                        low = balance if low is None else min(low,balance)
                        if balance<0:
                            stop = t
                            break
                    self.assertEqual(case["stop"],[stop,low])

    def test_clock(self):
        for name in ("timing.json","timing_repeat.json"):
            clock = json.loads((HERE/name).read_text())
            self.assertEqual(set(clock["panels"]),set(self.prior))
            for group in clock["panels"].values():
                self.assertEqual(len(group["roots"]),8)
                for times in group["roots"]:
                    self.assertEqual(set(times),{f"{k}_{b}" for k,b in CLOCKED})
                    for events in times.values():
                        self.assertEqual(len(events),3)
                        for event in events:
                            self.assertEqual(set(event),{"eager","lazy"})
                            for trial in event.values():
                                self.assertEqual(len(trial),REPEATS)
                                self.assertTrue(all(len(v)==2 and min(v)>0 for v in trial))
