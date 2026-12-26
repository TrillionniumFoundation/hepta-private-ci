"""Audit frozen summaries and check the paired conditional-moment procedure."""
from control import *
from assignment import BALANCED,allocate,execute_quota
from symmetry import refit,RIDGE,regress
from test_network import example
import unittest,json


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


def risk(values):
    return np.log(np.mean(np.exp(ETA*np.array(values)),axis=0))/ETA


class ResultTests(unittest.TestCase):
    def test_free(self):
        rows=read("training")
        self.assertEqual(len({r["digest"] for r in rows.values()}),60)
        for key,r in rows.items():
            self.assertEqual(r["last"][0],128)
            self.assertLess(r["last"][1],r["initial"][1])
            self.assertGreater(min(r["movement"].values()),0.)
            self.assertEqual(len(r["movement"]),13)
            self.assertLessEqual(r["selected"][2],min(r["initial"][2],r["last"][2]))
        for name in ("additional","reference"):
            doc=read(name)
            self.assertEqual(set(doc["runs"]),set(rows))
            for label,total in doc["summary"].items():
                clock,mode,eta=label.split("-")
                parts=[doc["runs"][f"{clock}-{mode}-{s}-{eta}"] for s in SEEDS]
                counts=np.sum([z["counts"] for z in parts],axis=0)
                np.testing.assert_array_equal(counts,total["actions"])
                np.testing.assert_array_equal(np.bincount(A,weights=counts),total["first"])
                np.testing.assert_array_equal(np.bincount(B,weights=counts),total["second"])
                self.assertEqual(counts.sum(),len(SEEDS)*doc["n"])
                self.assertAlmostEqual(total["ce"][0],risk([z["ce"] for z in parts]),places=12)
                self.assertEqual(int(counts@MAC),sum(z["paid_mac"] for z in parts))
                for alias,index in (("last_matched",1),("all_matched",2),("fixed",3),("stop",6)):
                    delta=total["ce"][0]-total["ce"][index]
                    self.assertAlmostEqual(delta,doc["tests"][label+"_vs_"+alias]["delta"],places=12)
                self.assertLess(max(z["max_error"] for z in parts),1.e-10)

    def test_quotas(self):
        weights=read("quotas")
        self.assertEqual(sum(weights["dev"]),955)
        np.testing.assert_array_equal(weights["balanced"],BALANCED)
        for section,w in weights.items():
            for dataset in ("additional","reference"):
                table=read("quota_"+dataset+"_"+section)
                cost=0
                for n,batch in table["usage"].items():
                    q=allocate(int(n),w)
                    np.testing.assert_array_equal(q,batch["quota"])
                    self.assertEqual(batch["mac"],int(q@MAC))
                    cost+=batch["mac"]*batch["batches"]
                self.assertEqual({r["total_mac"] for r in table["runs"].values()},{cost})
                for label,total in table["summary"].items():
                    clock,mode,eta=label.split("-")
                    records=[table["runs"][f"{clock}-{mode}-{s}-{eta}"] for s in SEEDS]
                    self.assertAlmostEqual(risk([z["ce"] for z in records]),total["ce"][0],places=12)
                    self.assertLess(max(z["dual"] for z in records),1.e-9)
                    self.assertLess(max(z["max_error"] for z in records),1.e-10)

    def test_conditional(self):
        rng=np.random.default_rng(4780)
        x=rng.normal(size=(14,5))
        y=rng.normal(size=(14,4))
        w=balanced(np.arange(14)%3)
        for lam in RIDGE:
            beta,bias=regress(x,y,w,lam)
            residual=x@beta+bias-y
            np.testing.assert_allclose(w@residual,0.,atol=1.e-12)
            np.testing.assert_allclose((x.T*w)@residual+lam*beta,0.,atol=1.e-12)
        data=example(24)
        dev=(np.arange(15)+48,*example()[1:])
        a,x,y=g.packet(data)
        prep=prepare(x,y)
        p=start(4)
        models,trials=refit(p,prep,data,dev)
        def decide(model,clock):
            return execute_quota(model,prep,"event",clock,data[1],data[3][:,:20],data[4][:,:5],
                                 allocate(24,BALANCED))[1]
        for clock in CLOCKS:
            r=trials[clock]
            self.assertEqual(r["penalty"],RIDGE[int(np.argmin(r["dev_mse"]))])
            assigned=decide(models[clock],clock)
            np.testing.assert_array_equal(A[assigned],A[decide(p,clock)])
            # A common matrix repeated across first actions must recover the original model.
            repeated=dict(p,conditional=np.tile(p["second"][None],(4,1,1)),intercept=p["bias"])
            np.testing.assert_array_equal(decide(repeated,clock),decide(p,clock))

    def test_symmetry(self):
        doc=read("symmetry")
        w=doc["quotas"]
        np.testing.assert_array_equal(np.array(w["dev"])+w["reverse"],w["pooled"])
        for item in doc["fit"].values():
            for r in item.values():
                self.assertEqual(r["penalty"],RIDGE[int(np.argmin(r["dev_mse"]))])
        for dataset in ("additional","reference"):
            for section,row in doc[dataset].items():
                total=0
                for size,record in row["usage"].items():
                    q=allocate(int(size),w[section])
                    np.testing.assert_array_equal(q,record["quota"])
                    total+=record["batches"]*int(q@MAC)
                self.assertEqual({r["mac"] for r in row["runs"].values()},{total})
                self.assertLess(max(r["dual"] for r in row["runs"].values()),1.e-9)
                self.assertLess(max(r["max_error"] for r in row["runs"].values()),1.e-10)
                values={clock:risk([row["runs"][f"{clock}-event-{s}-1.5"]["ce"] for s in SEEDS])
                        for clock in CLOCKS}
                paired=row["comparisons"]
                self.assertAlmostEqual(values["feedback"][0]-values["committed"][0],
                                       paired["joint"]["delta"],places=12)
                for clock in CLOCKS:
                    self.assertAlmostEqual(values[clock][1]-values[clock][2],
                                           paired[clock]["delta"],places=12)
                overall=risk(list(values.values()))
                self.assertAlmostEqual(overall[1]-overall[2],paired["both"]["delta"],places=12)


if __name__=="__main__":
    unittest.main()
