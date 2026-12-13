"""Independent exhaustive optimizers, causal interventions and cost accounting."""
from spend import *
from symmetry import refit
from test_network import example as synthetic
from itertools import product
import unittest,json


class BudgetTests(unittest.TestCase):
    def test_integer(self):
        rng=np.random.default_rng(1123)
        for n in range(1,6):
            cost=np.array([0,2,2,6,10])
            options=np.array(list(product(range(5),repeat=n)))
            for scores in (rng.normal(size=(n,5)),rng.integers(-3,3,(n,5)).astype(float)):
                scores[0,3]=-np.inf
                values=scores[np.arange(n),options].sum(1)
                costs=cost[options].sum(1)
                for amount in range(n*10+1):
                    for hard in (False,True):
                        eligible=costs==amount if hard else costs<=amount
                        if not eligible.any() or not np.isfinite(values[eligible]).any():
                            with self.assertRaises(ValueError):
                                exact(scores,cost,amount,hard)
                            continue
                        best=values[eligible].max()
                        result=exact(scores,cost,amount,hard)
                        self.assertAlmostEqual(result[2],best)
                        self.assertGreaterEqual(relaxation(scores,cost,amount,hard)+1.e-10,best)
                        if not hard:
                            self.assertAlmostEqual(frontier(scores,cost,amount)[2],best)

    def test_causality(self):
        from control import prepare,start
        train=synthetic(30)
        dev=(np.arange(15)+48,*synthetic()[1:])
        a,x,y=g.packet(train)
        prep=prepare(x,y)
        p=start(430)
        models,_=refit(p,prep,train,dev)
        policy,info=planner(p,prep,train,dev)
        self.assertEqual(info["penalty"],RIDGE[np.argmin(info["dev_mse"])])
        words=dev[1]
        a=dev[3][:,:20]
        v=dev[4][:,:5]
        modified=a.copy()
        modified[:,12:]=.8
        video=v.copy()
        video[:,3:]=.1
        for cap in (*CAPS,START):
            for strict in (False,True):
                result=[]
                for clock in models:
                    args=models[clock],prep,policy,clock,words
                    out,choices,cost,planned,report=run(*args,a,v,cap,strict)
                    out1,changed,used,plan1,stats=run(*args,modified,video,cap,strict)
                    np.testing.assert_array_equal(planned,plan1)
                    np.testing.assert_array_equal(A[choices],A[changed])
                    if clock=="committed":
                        np.testing.assert_array_equal(choices,changed)
                    if cap==START:
                        self.assertTrue(np.all(choices==0))
                    self.assertLessEqual(cost.sum(),cap*len(words))
                    result.append((choices,cost,planned))
                late,early=result
                np.testing.assert_array_equal(A[late[0]],A[early[0]])
                np.testing.assert_array_equal(late[2],early[2])
                if strict:
                    self.assertEqual(late[1].sum(),early[1].sum())

    def test_zero(self):
        with self.assertRaises(ValueError):
            exact(np.array([[0.,1.]]),np.array([0,2]),1,True)
        p,c,v=frontier(np.zeros((3,2)),np.array([0,100]),200)
        self.assertEqual(c,0)
        np.testing.assert_array_equal(p,np.zeros(3))

    def test_archive(self):
        from control import HERE
        archive=json.loads((HERE/"budget.json").read_text())
        self.assertEqual(len(archive["fit"]),10)
        for r in archive["fit"].values():
            self.assertEqual(r["penalty"],RIDGE[np.argmin(r["dev_mse"])])
        for key in ("additional","reference"):
            for cap in CAPS:
                eq=archive[key]["equal"+str(cap)]
                limit=archive[key]["limit"+str(cap)]
                for table in (eq,limit):
                    n=table["n"]
                    self.assertEqual(table["cap"],cap)
                    records=list(table["runs"].values())
                    observed=np.array([r["ce"] for r in records])
                    agg=np.log(np.exp(g.ETA*observed).mean(0))/g.ETA
                    np.testing.assert_allclose(agg,table["ce"],atol=1.e-12,rtol=0.)
                    self.assertLess(max(r["max_error"] for r in records),1.e-10)
                    for r in records:
                        counts=np.array(r["calls"])
                        np.testing.assert_array_equal(counts.sum(1),[n,n,n])
                        for j in (0,1):
                            self.assertLessEqual(r["mac"][j],n*cap)
                            self.assertEqual(r["mac"][j],int((INCREMENT+START)@counts[j]))
                            np.testing.assert_array_equal(np.bincount(A,weights=counts[j]),
                                                          np.bincount(A,weights=counts[2]))
                            self.assertGreaterEqual(r["ce"][j]+1.e-12,r["ce"][2])
                            if table is eq:
                                self.assertEqual(r["mac"][j],int((INCREMENT+START)@counts[2]))
                    np.testing.assert_array_equal(np.sum([r["calls"] for r in records],0),table["calls"])
                    np.testing.assert_array_equal(np.sum([r["mac"] for r in records],0),table["total_mac"])
                    for name,i,j in (("feedback",0,1),("provisional",0,3),("no_price",4,5),("gap",0,2)):
                        self.assertAlmostEqual(agg[i]-agg[j],table["tests"][name]["delta"],places=12)
                self.assertEqual(eq["calls"][2],limit["calls"][2])
                self.assertLessEqual(limit["ce"][2],eq["ce"][2]+1.e-12)


if __name__=="__main__":
    unittest.main()
