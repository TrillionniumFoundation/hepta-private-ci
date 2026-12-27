import unittest
import hashlib
from pathlib import Path
from belief import BITS, law, tables, metrics, run, OPEN, TREES, np, json
import partial,order,imperfect,bundle

ROOT=Path(__file__).resolve().parent


def load(key):
    return json.loads((ROOT/(key+".json")).read_text())


class Choice(unittest.TestCase):
    def check_numeric(self,x,y):
        if isinstance(x,dict):
            self.assertEqual(x.keys(),y.keys())
            for k in x:
                self.check_numeric(x[k],y[k])
        elif isinstance(x,list):
            for a,b in zip(x,y,strict=True):
                self.check_numeric(a,b)
        elif isinstance(x,float):
            self.assertAlmostEqual(x,y,places=9)
        else:
            self.assertEqual(x,y)

    def test_cloud(self):
        for name,key in [("belief","kaggle"),("partial","colab"),("order","kaggle"),("imperfect","colab")]:
            with self.subTest(name=name):
                direct=name in ("order","imperfect")
                data=load(name+"_cloud") if direct else load("cloud")[key]
                log=data["log"]
                src=(ROOT/(name+".py")).read_bytes() if direct else bundle.source(key).encode()
                self.assertEqual(log[0]["source_sha256"],hashlib.sha256(src).hexdigest())
                self.assertEqual(log[0]["provider"],key)
                self.assertEqual(log[-3]["state"],"COLLECTED")
                self.assertIs(log[-2]["compute_succeeded"],True)
                if key=="colab":
                    self.assertEqual(log[-2]["release"],"confirmed")
                raw=data["result"].encode()
                self.assertEqual(len(raw),log[-1]["result_bytes"])
                self.assertEqual(hashlib.sha256(raw).hexdigest(),log[-1]["result_sha256"])
                self.check_numeric(json.loads(raw),load(name+"_results"))

    def test_geometry(self):
        self.assertEqual(len(TREES),36)
        self.assertEqual(len(OPEN),12)
        p,w=law()
        signal,l=tables(w)
        for i,(a,b,c) in enumerate(TREES):
            for q,bits in enumerate(BITS):
                self.assertEqual(signal[i,q],bits[a])
                e=bits.copy()
                e[a]=e[c if bits[a] else b]=0
                np.testing.assert_allclose(l[:,i,q],.65*w@e+.35*e.any())
        np.testing.assert_allclose(p.sum(1),1)

    def test_estimates(self):
        d=run()
        self.check_numeric(d,load("belief_results"))
        self.assertGreater(d["information"][-1],.04)
        self.assertLess(d["fits"]["6144"]["joint_exp"][0],d["fits"]["6144"]["product_exp"][0])

    def test_robust(self):
        d=partial.run_partial()
        for r in d["contexts"]:
            self.assertAlmostEqual(r["known"],r["3"]["robust_ce"])
            self.assertLessEqual(r["2"]["robust_ce"],r["open"]+1.e-9)
            self.assertGreaterEqual(r["1"]["robust_ce"]+1.e-9,r["2"]["robust_ce"])
        self.assertGreater(d["parity"]["regret_moment"],.07)

    def test_order(self):
        for n in range(3,7):
            for k in range(2,n):
                for sign in (1,-1):
                    v,_=order.solve(n,k,.8*sign,.1)
                    self.assertAlmostEqual(v,order.analytic(n,k,.8,.1))
        for _,_,s,t,p,q in load("order_results")["samples"]:
            self.assertEqual(t,order.needed(s))
            self.assertLessEqual(p,.05)
            self.assertGreater(q,.05)

    def test_imperfect(self):
        d=imperfect.run()
        self.check_numeric(json.loads(json.dumps(d)),load("imperfect_results"))
        self.assertEqual(d["hedge"]["probability"],"3893/4220")
        self.assertGreater(d["pilot"][0]["maximum_price"],.006)
        self.assertEqual(d["pilot"][-1]["maximum_price"],0.)


if __name__=="__main__":
    unittest.main()
