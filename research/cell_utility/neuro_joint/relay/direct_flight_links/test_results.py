from unittest import TestCase
from .report import read
from .run import digest,lock


class Reports(TestCase):
    def test_all(self):
        previous = read("../direct_flight_hintcode/results")
        historical = read("../direct_flight_hint/results")
        current = read()
        self.assertEqual(current["short"],digest(previous))
        self.assertEqual(current["source"],lock())
        for name in ("original","exchanged"):
            self.assertEqual(current[name]["physical"],historical[name]["physical"])
            data = current[name]["observed"]
            self.assertEqual(len(data["rows"]),17)
            for j,r in enumerate(data["rows"]):
                for i,key in enumerate(data["policies"]):
                    d = dict(zip(data["fields"],r["values"][key],strict=True))
                    self.assertEqual(d["wire"],sum(d[k] for k in
                                     ("short_up","short_down","complete_up","complete_down","controls")))
                    self.assertEqual(d["net"],1000*d["hit"]-d["wire"])
                    self.assertEqual(d["net8"],d["net"]-8*d["messages"])
                    self.assertEqual(d["net32"],d["net"]-32*d["messages"])
                    self.assertEqual(d["hit"],sum(bool(e[i]) for e in r["events"]))
                    self.assertEqual(d["two"],sum(e[i].bit_count()==2 for e in r["events"]))
                    self.assertTrue(all(e[i] or not e[0] for e in r["events"]))
                    self.assertLessEqual(d["active"],d["edges"])
                    self.assertLessEqual(d["edges"],49)
                    self.assertLessEqual(d["answers_unique"],min(d["answers"],d["trials"]))
                    self.assertLessEqual(d["trials"]**2,d["edges"]*d["squares"])
                    self.assertLessEqual(d["peak"]**2,d["squares"])
                    if key in ("all","private"):
                        old = previous[name]["past_notify" if key=="all" else "past_private"][j]
                        self.assertEqual((d["short_up"],d["short_down"]),(old["up"][2],old["down"][2]))
                    if key[-1].isdigit():
                        self.assertEqual(d["trials"],int(key[-1])*d["seeds"])
                        if key.startswith("ring"):
                            self.assertLessEqual(d["edges"],8*int(key[-1]))
                        if key.startswith("rolling"):
                            self.assertEqual(d["different"],0)
