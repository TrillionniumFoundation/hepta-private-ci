from .report import read,root,HERE,json,F
import unittest


class Check(unittest.TestCase):
    def test_probability(self):
        v = read()
        self.assertEqual(v["prior"],root(json.loads((HERE/"../direct_poll_trade/results.json").read_bytes())))
        self.assertEqual(len(v["scenarios"]),12)
        for key,item in v["scenarios"].items():
            a,r,cost = key.rsplit("/",2)
            n = item["n"]
            x,y = map(F,v["params"]["pass"])
            opts = item["options"]
            self.assertEqual(sum(F(z["prob"]) for z in opts),1)
            p = sum(F(z["prob"])*x**z["weak"]*y**z["strong"] for z in opts)
            self.assertEqual(F(item["pass_rate"]),p)
            self.assertLessEqual(p,F(a))
            self.assertEqual(item["transfer"],int(cost))
            self.assertEqual(item["previous"]["n"],n-1)
            self.assertLessEqual(F(item["previous"]["net"]),0)
            if int(r)==0:
                self.assertEqual(len(opts),1)
                if opts[0]["strong"]:
                    self.assertGreater(p*x/y,F(a))

    def test_accounts(self):
        for key,item in read()["scenarios"].items():
            m = F(item["mean"])
            n = item["n"]
            t = F(item["threshold"])
            fixed = 5*item["transfer"]
            self.assertEqual((151*t-144)*m-5*(n-m)-fixed,0)
            self.assertEqual(7*m-5*(n-m)-fixed,F(item["shared"]))
            self.assertGreater(F(item["shared"]),0)
            self.assertEqual(-5*(n-m)-fixed,F(item["boundary"]))
            self.assertEqual(136*m+148*(n-m)+fixed,F(item["spent"]))
            self.assertLessEqual(F(item["spent"]),item["reserve"])
