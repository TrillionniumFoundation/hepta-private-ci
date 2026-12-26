from unittest import TestCase
import json
from .run import HERE,TARGET,lock,digest
from .window import ARMS,clock_price
from .report import summary


class Recorded(TestCase):
    def test_comparison(self):
        data,target = [json.loads((d/"results.json").read_bytes()) for d in (HERE,TARGET)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["target"],digest(target))
        for role in ("original","exchanged"):
            obs = data[role]["observed"]
            self.assertEqual(obs["price"],clock_price())
            self.assertEqual({p["seed"] for p in obs["old"]},set(range(-1,16)))
            self.assertEqual({p["seed"] for p in obs["new"]},set(range(16)))
            self.assertEqual(len({p["calendar"] for p in obs["old"]}),1)
            self.assertEqual(len({p["calendar"] for p in obs["old"]+obs["new"]}),17)
            for p in obs["old"]+obs["new"]:
                trial = p["methods"]
                self.assertEqual(set(trial),set(ARMS))
                self.assertEqual(p["common_calls"],4860+p["primary"][0]+p["first"][0])
                self.assertEqual(p["common_scans"],p["primary"][5]+p["primary"][6]+p["first"][4])
                for v in trial.values():
                    events = v["events"]
                    e = sum(1<<p["union"].index(u) for u,k in events)
                    self.assertEqual(e,v["record"][0])
                    self.assertEqual(e.bit_count(),v["calls"])
                    self.assertEqual(len({(u//384,u%8) for u,k in events}),v["calls"])
                    self.assertGreaterEqual(v["scans"],0)
                for key in ("matched","local"):
                    all_cases = [trial[key+str(j)] for j in range(4)]
                    if not any(s["conflicts"] for s in [trial[key],trial["gate"],*all_cases]):
                        for j,c in enumerate(all_cases):
                            active = [t for t in trial[key]["events"] if t[0]//8%4==j]
                            quiet = [t for t in trial["gate"]["events"] if t[0]//8%4!=j]
                            self.assertEqual(c["events"],sorted(active+quiet))
                self.assertEqual(sum(trial["matched"+str(j)]["record"][3] for j in range(4)),
                                 trial["matched"]["record"][3])
            for key in ARMS:
                values,positions,win,loss = summary(obs["new"],key)
                self.assertEqual(values[0],sum(positions))
                self.assertLessEqual(win+loss,16)

    def test_delays(self):
        from .lags import interval,lags
        demand = dict(record=[3,72,20,0,0],events=[[8,5],[24,6]])
        self.assertEqual(interval(demand,0,0),[1,964,964])
        demand["events"] = [[9,5],[25,6]]
        self.assertEqual(interval(demand,0,0),[1,946,982])
        data = json.loads((HERE/"results.json").read_bytes())
        for role in ("original","exchanged"):
            for group in ("old","new"):
                panels = data[role]["observed"][group]
                for arm in ARMS:
                    value = summary(panels,arm)[0]
                    for i,c in enumerate((0,8,32),1):
                        rows = lags(panels,arm,c)
                        self.assertEqual(rows[-1],[value[0],value[i],value[i]])
                        self.assertTrue(all(v[1]<=v[2] for v in rows))
