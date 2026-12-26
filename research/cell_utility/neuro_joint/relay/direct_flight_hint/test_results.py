from unittest import TestCase
from .report import read
from .run import digest,lock


class Results(TestCase):
    def test_match(self):
        older = read("../direct_flight_synergy/results")
        actual = read()
        half = read("../direct_flight_half/results")
        self.assertEqual(actual["half"],digest(half))
        self.assertEqual(actual["source"],lock())
        self.assertEqual(actual["comparison"],digest(older))
        for name in ("original","exchanged"):
            rows = actual[name]["observed"]
            self.assertEqual(actual[name]["physical"],older[name]["physical"])
            for p,old in zip(rows["panels"],older[name]["observed"]["panels"],strict=True):
                self.assertEqual(len(p["sizes"]),12)
                for history in zip(*p["sizes"],strict=True):
                    n = 0
                    for total,latest in history:
                        self.assertLessEqual(max(n,latest),total)
                        self.assertLessEqual(total,n+latest)
                        n = total
                events = p["observed"]
                for event,prior in zip(events,old["positive"],strict=True):
                    if event is None:
                        self.assertEqual(prior["kind"],"local")
                        continue
                    kind,(strict,loose,any_high),services = event
                    self.assertEqual(kind,prior["kind"])
                    self.assertLessEqual(int(any(services)),strict)
                    self.assertLessEqual(strict,min(loose,any_high))
                    self.assertEqual(bool(services[0]),bool(prior["gate"]))
                    for mask in services:
                        if mask:
                            self.assertTrue(any(n & mask == n for n in prior["supports"]))
                            self.assertIn(mask.bit_count(),(1,2))
                for i,k in enumerate(rows["rules"]):
                    v = p["methods"][k]
                    data = dict(zip(rows["fields"],v["counts"],strict=True))
                    grants = [e[2][i] for e in events if e and e[2][i]]
                    self.assertEqual(data["hit"],len(grants))
                    self.assertEqual(data["two"],sum(g.bit_count()==2 for g in grants))
                    self.assertEqual(sum(v["rewards"]),8000*data["hit"])
                    self.assertEqual(data["wire"],data["half_bytes"]+data["complete_up"]+
                                     data["down_bytes"]+data["complete_down"]+data["controls"])
                    self.assertEqual(data["half_bytes"],8*data["sent"]+3*data["half_batches"]+4*data["answers"])
                    self.assertEqual(data["down_bytes"],8*data["relayed"]+3*data["relayed_batches"])
                    self.assertEqual(data["relayed"],6*data["forwarded"]+data["root_seeds"])
                    self.assertLessEqual(data["response_updates"],data["answers"])
                    self.assertLessEqual(data["answers"],data["active_seed_steps"])
                    self.assertLessEqual(data["screened"],p["candidates"][0])
                    self.assertEqual(data["screened"],sum(data[k] for k in ("repeat","redundant","qualified")))
                    if k.endswith("_private"):
                        self.assertFalse(data["answers"] or data["down_bytes"])
                    self.assertEqual(data["controls"],18*data["requests"])
                    self.assertEqual(data["net"],1000*data["hit"]-data["wire"])
                    self.assertLessEqual(data["net"],data["ceiling"])
                    self.assertEqual(data["net32"],data["net"]-160*data["requests"])
                    if k=="gate":
                        self.assertEqual(data["hit"],old["old"][1]-old["old"][0])
                        self.assertEqual(data["half_bytes"],0)
