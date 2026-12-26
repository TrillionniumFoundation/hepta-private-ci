from unittest import TestCase
from .report import read
from .run import digest,lock


class Results(TestCase):
    def test_match(self):
        older = read("../direct_flight_synergy/results")
        actual = read()
        self.assertEqual(actual["source"],lock())
        self.assertEqual(actual["comparison"],digest(older))
        for name in ("original","exchanged"):
            rows = actual[name]["observed"]
            self.assertEqual(actual[name]["physical"],older[name]["physical"])
            for p,old in zip(rows["panels"],older[name]["observed"]["panels"],strict=True):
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
                                     data["complete_down"]+data["controls"])
                    self.assertEqual(data["half_bytes"],8*data["sent"]+3*data["half_batches"])
                    self.assertEqual(data["controls"],18*data["requests"])
                    self.assertEqual(data["net"],1000*data["hit"]-data["wire"])
                    self.assertLessEqual(data["net"],data["ceiling"])
                    self.assertEqual(data["net32"],data["net"]-160*data["requests"])
                    if k=="one":
                        self.assertEqual(data["sent"],data["half_batches"])
                    if k=="gate":
                        self.assertEqual(data["hit"],old["old"][1]-old["old"][0])
                        self.assertEqual(data["half_bytes"],0)
