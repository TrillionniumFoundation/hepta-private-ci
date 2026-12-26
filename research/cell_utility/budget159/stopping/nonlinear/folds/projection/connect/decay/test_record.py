import json
from pathlib import Path
import unittest
from hashlib import sha256

if __package__:
    from .pathway import pick
else:
    from pathway import pick

HERE = Path(__file__).resolve().parent


def get(name):
    return json.loads((HERE/(name+".json")).read_bytes())


class History(unittest.TestCase):
    def test_registry(self):
        fit = get("decay")
        data = get("decay_eval")
        src = get("decay_split")
        for doc in (fit,data,src):
            for f,expected in doc["pins"].items():
                self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),expected)
        for k in ("retail","airline"):
            self.assertEqual(len(fit[k]),5)
            for fold,r in zip(data[k]["folds"],fit[k],strict=True):
                self.assertEqual(pick(r["dev"]),r["chosen"])
                self.assertLess(max(r["errors"]),1.e-9)
                for tag,i in r["chosen"].items():
                    self.assertEqual(fold[tag],fold["p"+str(i)])
            self.assertFalse(data[k]["passes"])

    def test_exact_counts(self):
        # Convolve attainable totals with multiplicity independent of the NumPy enumeration.
        for k,required,passed,basic in (("airline",[2559,744,17,640,1919],0,0),
                                       ("retail",[11728,5164,33,2752,8976],13,71)):
            s = get("decay_split")[k]
            self.assertEqual(required,s["required"])
            states = {(0,0,0,0):1}
            for f,v in zip(get("decay_eval")[k]["folds"],s["external"],strict=True):
                z = {}
                for (a,b,c,d),n in states.items():
                    for i,r in enumerate(v):
                        row = f["p"+str(i)]
                        u = (a+row["correct"],b+row["selected"],c+row["exact"],d+r)
                        z[u] = z.get(u,0)+n
                states = z
            self.assertEqual(sum(states.values()),9**5)
            total = []
            for prefix in (3,5):
                total.append(sum(n for (a,b,c,d),n in states.items()
                                 if all(x>=y for x,y in zip([a,b,c,d,a-d],required[:prefix]))))
            self.assertEqual(total,[basic,passed])
            self.assertEqual((s["basic"],s["feasible"]),(basic,passed))
            self.assertEqual(len({tuple(row) for row in s["witnesses"]}),passed)
