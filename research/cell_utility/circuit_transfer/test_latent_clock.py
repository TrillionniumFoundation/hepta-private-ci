import json
from statistics import median
import unittest

import latent_clock as c
from latent_clock import ALL,METHOD,TOPICS,l,s


def totals(rounds):
    return {m:[round(median(sum(t["methods"][m][k][j] for t in r["results"])/1e6
                            for r in rounds),3)
               for k in ("selected","search") for j in (0,1)] for m in METHOD}


class Metrics(unittest.TestCase):
    def setUp(self):
        self.rounds = json.loads((l.HERE/"latent_clock.json").read_bytes())["rounds"]
        self.first,self.more = s.locks()

    def test_costs(self):
        self.assertEqual(totals(self.rounds),{
            "joint16":[19.683,24.59,19.683,24.59],
            "linear":[132.275,132.422,531.132,531.419],
            "relu":[924.369,925.384,5658.509,5667.005],
            "zero_linear":[93.144,93.151,989.247,989.683],
            "zero_relu":[418.044,418.098,11006.839,11011.817],
            "cross_entropy":[2542.426,2545.482,16398.494,16408.524]})

    def test_pairs(self):
        for phase,(r,shift) in enumerate(zip(self.rounds,(0,3,1,4),strict=True)):
            self.assertEqual(r["order"],list(METHOD[shift:]+METHOD[:shift]))
            for t,row in zip(TOPICS,r["results"],strict=True):
                self.assertEqual(t,row["topic"])
                self.assertEqual(set(METHOD),set(row["methods"]))
                for name,record in row["methods"].items():
                    used = record["selected"]
                    self.assertTrue(len(used)==2 and all(v>0 for v in used))
                    if name=="joint16":
                        self.assertEqual(used,record["search"])
                        continue
                    bench = self.first if name in ALL[:2] else self.more
                    path = bench[t]["paths"][name]
                    trials = record["trials"]
                    self.assertEqual(len(trials),4)
                    self.assertEqual(list(map(sum,zip(*(x["last"] for x in trials)))),record["search"])
                    for j,v in enumerate(trials):
                        lock = path["trials"][(phase+j)%4]
                        self.assertEqual((v["seed"],v["lr"]),(lock["seed"],lock["lr"]))
                        if [v["seed"],v["lr"]]==path["chosen"][:2]:
                            self.assertTrue(all(0<x<=y for x,y in zip(used,v["last"],strict=True)))
                        threshold = self.first[t]["goal"]
                        first = next((a[0] for a in lock["runs"] if a[1]<=threshold),None)
                        self.assertEqual((first,lock["first"]),(v["first"],v["first"]))
                        if first is None:
                            self.assertIsNone(v["at"])
                        else:
                            self.assertTrue(all(0<x<=y for x,y in zip(v["at"],v["last"],strict=True)))
        self.assertEqual([sum(v["first"] is not None for t in self.rounds[0]["results"]
                              for v in t["methods"][name]["trials"]) for name in ALL],[0,0,12,6,0])


if __name__=="__main__":
    unittest.main()
