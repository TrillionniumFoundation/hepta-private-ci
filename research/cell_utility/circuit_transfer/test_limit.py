from pathlib import Path
import json
import os
from random import Random
import unittest
import limit_cell as c
import limit_fit as fit
import limit_replay as r


def read(f):
    return json.loads(Path(__file__).with_name(f+".json").read_bytes())


class Limit(unittest.TestCase):
    def test_cap(self):
        for L in c.LIMITS:
            self.assertEqual(c.censor(1,L,L),(1,L))
            if L<250:
                self.assertEqual(c.censor(1,L+1,L),(0,L))
            self.assertRaises(ValueError,c.censor,0,0,L)
        a = c.Limited([[1,None,list(range(10))]]*50,20,"learn",32)
        j = a.request(0,1)
        self.assertRaises(ValueError,a.reply,j,1,33)
        self.assertEqual(a.pending,j)
        a.reply(j,0,32)
        self.assertEqual(a.gain[j],-34)

    def test_worst(self):
        rng = Random(2996)
        K = 100
        for L in c.LIMITS:
            for arm in c.ARMS:
                a = c.Limited([[1,None,[5]*10]]*50,K,arm,L)
                for n in range(K):
                    x = a.padded.copy()
                    x.remove(0)
                    x.append(-a.ceiling)
                    self.assertEqual(a.worst(),4*sum(x)+20*sum(sorted(x)[:K//20])-8*(sum(a.load)+1))
                    j = a.request(n%10,rng.randrange(5))
                    if j>=0:
                        a.reply(j,rng.randrange(2),rng.randint(1,L))

    def test_baseline(self):
        for name,prior in read("prefix_priors").items():
            self.assertEqual(read("limit_priors")[name]["250"],[[d,z] for d,_,z in prior])
        for name,res in read("limit_score").items():
            for arm in ("learn","frozen","pair"):
                t = res["values"]["250"][arm]
                report = read("prefix_score")[name]["arms"][arm]
                self.assertEqual(t["digest"],read("prefix_streams")["blocks"][name]["decisions"][arm])
                for key in ("win","retries","calls","J","denials","below_stop"):
                    self.assertEqual(t[key],report[key])

    @unittest.skipUnless(os.getenv("MATRIX"),"aligned public responses")
    def test_all(self):
        matrix = os.environ["MATRIX"]
        self.assertEqual(fit.run(matrix),read("limit_priors"))
        self.assertEqual(json.loads(json.dumps(r.run(matrix),default=str)),read("limit_score"))
