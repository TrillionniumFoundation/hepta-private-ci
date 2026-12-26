from unittest import TestCase

from .policy import WIDTH,SIZE,PEERS,EPOCHS,MODES,METHODS,Learner,demand,plan,diagnostics
from .measure import apply,score,report,requirements


class TestPartners(TestCase):
    def test_permutations_and_balance(self):
        for e in range(EPOCHS):
            a = demand("x","steady",e)
            b = demand("x","switch",e)
            self.assertEqual(a==b,e<4)
            if e>=4:
                self.assertTrue(all(b[k]!=a[k] for k in a))
            for mode in MODES:
                calls = demand("x",mode,e)
                for j in range(WIDTH):
                    self.assertEqual({calls[i,j] for i in PEERS},PEERS)
                    self.assertTrue(all(calls[i,j]!=i for i in PEERS))

    def test_window(self):
        l = Learner()
        def choose(e,k):
            return plan("x",e,k,l.total,l.last)
        scope = choose(0,"history")
        self.assertEqual(scope[2],PEERS-{2})
        l.ingest(scope,[(2,0,True),(2,1,False),(2,3,True),(2,0,False)])
        self.assertEqual(choose(1,"history")[2],{3})
        self.assertEqual(len(choose(1,"refresh")[2]),2)
        l.ingest(choose(1,"history"),[])
        self.assertEqual(choose(2,"refresh")[2],PEERS-{2})
        self.assertEqual(choose(2,"history")[2],{3})
        with self.assertRaises(ValueError):
            l.ingest(choose(2,"history"),[(2,0,True)])
        with self.assertRaises(ValueError):
            l.ingest(scope,[(2,0,1)])
        self.assertEqual(choose(3,"history")[2],{3})
        with self.assertRaises(ValueError):
            choose(0,"informed")

    def test_score(self):
        calls = demand("y","steady",0)
        rows = []
        for i,j in calls:
            for k in ["home","remote"]+["near"]*10:
                key = 32*i+j
                rows.append((i,j,k,{i:(1,key)},5,{key:(7,.004)},7))
        off,none = score(rows,calls,[set() for _ in PEERS])
        self.assertEqual(none,[])
        self.assertTrue(all(r["remote_hits"]==0 and r["home_routed"]==WIDTH for r in off))
        oracle = diagnostics(calls,[set() for _ in PEERS])["informed"]
        ok,bits = score(rows,calls,oracle)
        self.assertEqual(len(bits),SIZE*WIDTH)
        self.assertTrue(all(r["good"]==WIDTH and r["changed"]==WIDTH*10 for r in ok))
        panels = {k:[ok if k in ("history","all") else off]*EPOCHS for k in METHODS}
        checks = report(panels)["requirements"]["history"]
        self.assertTrue(checks["kl"] and checks["coverage"])
        self.assertFalse(checks["top"] or checks["sparse"])

    def test_no_leak(self):
        hits = {1:(1,32),3:(1,96),4:(2,128)}
        self.assertEqual(apply(hits,1,{3}),-1)
        self.assertEqual(apply(hits,1,{3,4}),128)
        self.assertEqual(apply(hits,1,{}),32)
        self.assertEqual(apply(hits,0,{}),-1)

    def test_capacity_thresholds(self):
        def make(x,edges):
            return dict(total=dict(remote_routed=x,edges=edges),kl_fails=0,top_fails=0)
        cases = {k:make(94,0) for k in METHODS}
        cases.update(history=make(95,10),all=make(100,100))
        self.assertTrue(all(requirements(cases,"history").values()))
        cases["random"] = make(95,0)
        self.assertFalse(requirements(cases,"history")["beats_random"])
