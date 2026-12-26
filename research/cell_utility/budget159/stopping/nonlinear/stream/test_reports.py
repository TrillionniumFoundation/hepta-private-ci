from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).parent


def read(stage):
    return json.loads((HERE/f"stream_{stage}.json").read_bytes())


class Frozen(unittest.TestCase):
    def test_files(self):
        for k,d in read("prior")["code"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),d)
        for stage, source, key in (("play","prior","prior"),("transfer","play","source")):
            self.assertEqual(read(stage)[key], sha256((HERE/f"stream_{source}.json").read_bytes()).hexdigest())

    def test_paired(self):
        prior, play, held = map(read, ("prior","play","transfer"))
        for dom, shape in (("airline",(120,1361,58,41)),("retail",(272,3378,178,113))):
            for case in ("full","restricted"):
                for name,r in play[dom][case].items():
                    self.assertEqual((r["trials"],r["observed"]),shape[:2])
                    self.assertEqual(r["accepted"],shape[2 if case=="full" else 3])
                    self.assertEqual(r["accepted"]+r["denied"],shape[2])
                    self.assertEqual(r["remove"]["restored"],prior[dom]["models"][name]["beta"])
                    self.assertEqual(r["rls_changed_ticks"],0)
                    self.assertLess(r["max_rls_error"],1e-8)
                    good = True
                    for k, m in r["macro"].items():
                        values = [F(u+v-x-y,a+b) for a,b,((x,y,_),(u,v,_)) in m["rows"]]
                        self.assertEqual(len(values),shape[0]//4)
                        if k=="all":
                            self.assertEqual(sum(a+b for a,b,_ in m["rows"]),shape[1])
                        delta = sum(values)/len(values)
                        leave_one = min((sum(values)-j)/(len(values)-1) for j in values)
                        self.assertEqual(delta,F(m["gain"]))
                        self.assertEqual(leave_one,F(m["min_loo"]))
                        self.assertEqual(min(values), F(m["worst"]))
                        good &= min(delta,leave_one)>0
                    self.assertEqual(good,r["passes"])
                    h = held[dom][case][name]
                    self.assertEqual(h["no_regression"],
                                     all(h["new"][j]>=h["old"][j] for j in ("old","new","o4")))
                    for s in ("claude","gpt","mini","o4"):
                        rows = h["vs"][s]["tasks"]
                        mean = sum(F(x,n) for g,x,n in rows)/len(rows)
                        self.assertAlmostEqual(float(mean),h["new"][s]-h["old"][s])


if __name__ == "__main__":
    unittest.main()
