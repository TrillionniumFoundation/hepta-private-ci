"""Brute force every first choice and terminal scenario for independent tiny fixtures."""
from bellman import *
from control import prepare,start
from symmetry import refit
from spend import planner
from test_network import example
from itertools import product
import unittest


class BellmanTests(unittest.TestCase):
    def test_exhaustive(self):
        rng=np.random.default_rng(5188)
        for cap in (60000,80000,98000):
            for strict in (True,False):
                values=rng.random((2,3,len(A)))
                expected=values.mean(1)
                feasible=[(i,j) for i,j in product(range(len(A)),repeat=2)
                          if 2*INITIAL+INCREMENT[i]+INCREMENT[j]<=2*cap]
                opt=max(feasible,key=lambda path:expected[0,path[0]]+expected[1,path[1]])
                spent=2*INITIAL+INCREMENT[opt[0]]+INCREMENT[opt[1]]
                scores={}
                for a,b in product(range(5),repeat=2):
                    paths=[(i,j) for i,j in feasible if A[i]==a and A[j]==b and
                          (not strict or 2*INITIAL+INCREMENT[i]+INCREMENT[j]==spent)]
                    if not paths:
                        continue
                    scores[a,b]=np.mean([max(values[0,r,i]+values[1,s,j] for i,j in paths)
                                      for r,s in product(range(3),repeat=2)])
                base,_,res,_,_=solve(values,False,strict,cap)
                self.assertEqual(res,spent)
                self.assertEqual(tuple(base),(A[opt[0]],A[opt[1]]))
                chosen,menu,money,premium,gain=solve(values,True,strict,cap)
                self.assertEqual(res,money)
                self.assertAlmostEqual(scores[tuple(chosen)],max(scores.values()))
                self.assertAlmostEqual(2*gain,max(scores.values())-scores[tuple(base)])
                self.assertAlmostEqual(2*premium,scores[tuple(base)]-expected[0,opt[0]]-expected[1,opt[1]])
                self.assertTrue(np.all(A[menu]==chosen))

    def test_option(self):
        # Two admissible future actions for the first request after its first emotion readout.
        values=np.zeros((2,2,len(A)))
        values[0,:,IND[3,1]]=1.5
        values[0,0,IND[1,1]]=2.
        values[0,1,IND[1,3]]=2.
        open_first=solve(values,False,False)[0]
        adaptive=solve(values,True,False)
        self.assertEqual(open_first[0],3)
        self.assertEqual(adaptive[0][0],1)
        self.assertAlmostEqual(adaptive[-1],.25)
        frozen=np.repeat(values.mean(1,keepdims=True),2,axis=1)
        self.assertAlmostEqual(solve(frozen,True,False)[-1],0.)

    def test_execution(self):
        tr=example(72)
        train=(np.arange(72)%48,*tr[1:])
        dev=(np.arange(15)+48,*example()[1:])
        a,x,y=g.packet(train)
        prep=prepare(x,y)
        p=start(33)
        models,_=refit(p,prep,train,dev)
        policy,_=planner(p,prep,train,dev)
        memory=bank(models,prep,policy,train)
        words,a,v=dev[1][:2],dev[3][:2,:20],dev[4][:2,:5]
        af=a.copy()
        vf=v.copy()
        af[:,12:]=.24
        vf[:,3:]=.13
        full=g.packet(tuple(s[:2] for s in dev))
        z=inputs(prep,full[1])
        states=g.roll(p,"event",z)
        for cap in (INITIAL,64000,80000,92000):
            for strict in (False,True):
                values=[]
                for adaptive in (False,True):
                    args=models["feedback"],prep,memory,words
                    out,paths,mac,r=deliver(*args,a,v,adaptive,strict,cap)
                    moved=deliver(*args,af,vf,adaptive,strict,cap)
                    np.testing.assert_array_equal(A[paths],A[moved[1]])
                    self.assertLessEqual(mac.sum(),2*cap)
                    if cap==INITIAL:
                        self.assertTrue(np.all(paths==0))
                    for i,path in enumerate(paths):
                        for lane in range(4):
                            k=2 if B[path]==lane+1 else 1 if A[path]==lane+1 else 0
                            expected=g.raw(p,prep,states[k][0],z[[4,7,5][k]],lane)[i]
                            if lane:
                                expected=np.rint(expected.clip(0.,1.)*255.)/255.
                            np.testing.assert_allclose(out[lane][i],expected,atol=1.e-12)
                    values.append(mac.sum())
                if strict:
                    self.assertEqual(values[0],values[1])

    def test_archive(self):
        from control import HERE
        import json
        hashes=[]
        for dataset,n in (("additional",216),("reference",646)):
            r=json.loads((HERE/("bellman_"+dataset+".json")).read_text())
            hashes.append(r["digests"])
            for setting in ("equal","limit"):
                totals=r[setting]
                rec=list(totals["runs"].values())
                self.assertEqual(len(rec),10)
                self.assertEqual(totals["total"],n*10*len(PAIRING))
                self.assertEqual(totals["predicted_switches"],totals["changed_pairs"])
                for j in ("changed_pairs","changed_last","changed_first","better","worse"):
                    self.assertEqual(totals[j],sum(v[j] for v in rec))
                self.assertLessEqual(totals["better"]+totals["worse"],totals["changed_pairs"])
                counted=np.sum([v["counts"] for v in rec],axis=0)
                np.testing.assert_array_equal(counted,totals["counts"])
                np.testing.assert_array_equal(counted.sum(1),[totals["total"]]*2)
                np.testing.assert_array_equal(counted@(INITIAL+INCREMENT),totals["mac"])
                if setting=="equal":
                    self.assertEqual(totals["mac"][0],totals["mac"][1])
                self.assertLessEqual(max(totals["mac"]),totals["total"]*CAP)
                for v in rec:
                    self.assertLess(v["max_error"],1.e-10)
                    self.assertGreaterEqual(v["first_gain"],-1.e-12)
                    self.assertGreaterEqual(v["continuation_premium"],-1.e-12)
                    np.testing.assert_allclose(v["ce"],np.log(np.exp(g.ETA*np.array(v["by_pairing"])).mean(0))/g.ETA,
                                               rtol=0.,atol=1.e-12)
                ce=np.log(np.exp(g.ETA*np.array([v["ce"] for v in rec])).mean(0))/g.ETA
                for name,i in (("primary",0),("no_price",2)):
                    test=totals["tests"][name]
                    self.assertAlmostEqual(ce[i]-ce[i+1],test["delta"],places=12)
        self.assertEqual(*hashes)


if __name__=="__main__":
    unittest.main()
