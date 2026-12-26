from fractions import Fraction as F
from unittest import TestCase
import json
from ..direct_flight_obscured.matrix import dot
from ..direct_flight_obscured.tree import alternatives
from .tree import setup,make,response
from .solve import replay,mix,decode,installed,baseline
from .run import HERE,BASIS,digest,lock,save


class Witness(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads((HERE/"results.json").read_bytes())
        cls.before = json.loads((BASIS/"results.json").read_bytes())

    def test_witness(self):
        data = self.records
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["prior"],digest(self.before))
        self.assertEqual(len(data["index"]),12)
        for token,row in data["tables"].items():
            self.assertEqual(token,",".join(map(str,row["terms"])))
            q = tuple(row["terms"][:4])
            self.assertEqual(row["laws"],save(alternatives(q[0])))
            self.assertEqual(row["controls"],save(baseline(q)))
            for paid,key in enumerate(("hidden","paid")):
                sol = row[key]
                actions = installed(q,paid,sol)
                upper,lower = F(sol["upper"]),F(sol["lower"])
                policy,nature = (tuple(map(F,sol[k])) for k in ("weights","prior"))
                self.assertTrue(sum(policy)==sum(nature)==1 and min(policy)>0 and min(nature)>=0)
                rows = [replay(q,paid,c)[0] for c in actions]
                values = tuple(dot(col,policy) for col in zip(*rows,strict=True))
                self.assertEqual(upper,max(values))
                self.assertEqual(values,tuple(map(F,sol["regrets"])))
                self.assertTrue(all(dot(r,nature)==upper for r in rows))
                self.assertTrue(all(v==upper for v,w in zip(values,nature,strict=True) if w))
                actual,oracle = response(q,paid,make(q,paid),nature)
                self.assertEqual(dot(actual,nature),lower)
                self.assertEqual(oracle,decode(setup(q,paid)[0],paid,0,bytes.fromhex(sol["oracle"]))[0])
                self.assertEqual(actual,replay(q,paid,oracle)[0])
                self.assertLessEqual(lower,upper)

    def test_every_transfer(self):
        data = self.records
        for token,row in data["tables"].items():
            role,group,name = next(k.split("/") for k,v in data["index"].items() if v==token)
            prev = self.before["tables"][self.before[role][group][name]]["hidden"]
            q = tuple(row["terms"][:4])
            for label,stored in row["transfer"].items():
                paid = label=="paid"
                sol = row[label] if label!="prior" else dict(prev,support=prev["policies"])
                codes = installed(q,paid,sol)
                weights = tuple(map(F,sol["weights"]))
                self.assertEqual(set(stored["targets"]),set(data["tables"]))
                for target,r in stored["targets"].items():
                    n,m,k,total,gross = data["tables"][target]["terms"]
                    goal = (n,m,k,total)
                    regret,net,asks = mix(goal,paid,codes,weights)
                    self.assertEqual(save([regret,net,asks]),[r[x] for x in ("regrets","increment","attempts")])
                    self.assertEqual(F(r["min_full"]),min(net)+F(gross,2)-11*m-2*n)
                    delta = min(baseline(goal).values())-max(regret)
                    self.assertEqual(F(r["delta"]),delta)
                    fees = r["costs"]
                    self.assertEqual(fees["cold_bank"],sum(1+len(bytes.fromhex(f)) for f in sol["support"]))
                    for key in ("bundled","selector","changing"):
                        z = fees["uses"][key]
                        if z is None:
                            self.assertLessEqual(delta,fees[key])
                        else:
                            gap = delta-fees[key]
                            self.assertTrue((z-1)*gap<=fees["cold_bank"]<z*gap)
