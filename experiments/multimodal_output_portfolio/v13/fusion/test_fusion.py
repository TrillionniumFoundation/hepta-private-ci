import json
import unittest
import numpy as np
from fusion import Solver,IDX,EMPTY,HERE,execute,PROB,posterior_service
from evaluate import score_row
from certificate import terminal,P,SENSOR,SERVICE,report


def small(lock=False,code=None):
    p,law = np.array(P)[None]/100,np.array(SENSOR)/100
    cost = np.array([[[terminal(x,c,y)/1000 for y in (0,1)] for c in (0,1)] for x in IDX])
    return Solver(p,law,cost,[0,1],[lock],code=code)


class Bellman(unittest.TestCase):
    def test_integer_enumeration(self):
        self.assertTrue(np.array_equal(np.array(SERVICE)/100,PROB))
        proof = report()
        self.assertEqual(proof,json.loads((HERE/"certificate.json").read_text()))
        plans = small().policies()
        plans["locked"] = small(True).pre()
        plans["alternative_initial"] = small(code=[1]).pre()
        self.assertLess(plans["adaptive"].value[0],plans["alternative_initial"].value[0])
        for name,cert in proof.items():
            exact = cert["numerator"]/cert["denominator"]
            self.assertAlmostEqual(exact,plans[name].value[0],13)
        self.assertLess(plans["adaptive"].value[0],plans["precommit"].value[0])
        self.assertAlmostEqual(plans["pure"].value[0],plans["locked"].value[0])

    def test_second_feedback_strictly_helps(self):
        from envelope import report as timing_report
        values = timing_report()
        self.assertEqual(values,json.loads((HERE/"envelope.json").read_text()))
        a,b,c = values["two"]["numerators"]
        self.assertGreater(a,b)
        self.assertGreater(b,c)
        a,b,c = values["single"]["numerators"]
        self.assertGreater(a,b)
        self.assertEqual(b,c)

    def test_integrate_all_branches(self):
        # Independent on-policy integration at every truth, signal and service
        # branch must recover the exact planned moment, including utility fees.
        rng = np.random.default_rng(1771)
        p,law = rng.dirichlet(np.ones(4),5),rng.dirichlet(np.ones(3),4)
        law = np.c_[law,np.zeros(4)]
        cost = rng.uniform(.15,.8,(81,4,4))
        solver = Solver(p,law,cost,[0,0,1,1],[False,True,True,False,True],.01,.035)
        plans = solver.policies()
        for name,plan in plans.items():
            for i,c in enumerate(solver.code):
                realized = sum(p[i,y]*law[y,s]*score_row(
                    plan,i,c,s,y,cost,solver.read_scale,solver.reset_scale)[0]
                    for y,s in np.ndindex(law.shape))
                self.assertAlmostEqual(realized,plan.value[i],12,msg=name)
            self.assertTrue(np.all(plans["adaptive"].value<=plan.value+1e-12),name)
        np.testing.assert_array_less(plans["precommit"].value,plans["retry_review"].value+1e-12)

    def test_draft_projection(self):
        from opening import all_drafts,other
        rng = np.random.default_rng(133)
        p,law = rng.dirichlet(np.ones(4),5),rng.dirichlet(np.ones(3),4)
        cost = rng.uniform(.15,.8,(81,4,4))
        args = p,law,cost,[0,0,1,2],[False,True,True,False,True],.01,.035
        v = all_drafts(*args)
        for c in range(4):
            sol = Solver(*args,code=np.full(5,c))
            np.testing.assert_allclose(v[:,c],sol.pre().value,atol=1e-13,rtol=0)
        np.testing.assert_array_equal(other(np.array([.2,.2,.8])),[.2,.2,.2])

    def test_service_memory(self):
        state = ((0,0,0,0),(1,0,0,0))
        # Failure of a high-reliability packet is strong evidence for regime 1.
        np.testing.assert_allclose(posterior_service(state),np.array([.1,.9])@PROB)
        solver = small()
        a = solver.pre().event(0,None)
        self.assertEqual(a[:2],("packet",0))
        b = a[4].event(0,None)
        self.assertEqual(b[0],"read")
        reset = b[1].event(0,1)
        self.assertEqual(reset[:3],("reset",1,0))
        self.assertAlmostEqual(reset[3],posterior_service(state)[0])

    def test_hia_protocol(self):
        from commit_hia import PROGRAM,source,reference
        self.assertEqual(PROGRAM.read_bytes(),source())
        for c in range(64):
            for d in range(64):
                value = reference(8+d,1,15,1,c,1)
                self.assertEqual(value>=0,c!=d and c//16==d//16)
                self.assertEqual(reference(8+d,1,15,2,c,0),-1)
        self.assertEqual(reference(5,4,15,0,0,0),-1)
        self.assertEqual(reference(5,3,15,0,0,0),5)
        self.assertEqual(reference(5,2,15,1,0,0),-1)
        self.assertEqual(reference(1,1,14,0,0,0),-1)

    def test_invalid_belief(self):
        cost = np.ones((81,2,2))
        with self.assertRaises(ValueError):
            Solver([[.2,.9]],np.eye(2),cost,[0,1],[False])
        with self.assertRaises(ValueError):
            Solver([[.2,.8]],np.eye(2),cost,[0,1],[False],reset_fee=-.1)
        with self.assertRaises(ValueError):
            Solver([[.2,.8]],[[1,0],[0,.2]],cost,[0,1],[False])


class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from bridge import load,torch,token_classes
        torch.set_num_threads(1)
        cls.g = load(None)
        cls.token = token_classes(cls.g)
        cls.tiers = list(cls.g.decoder.tiers())

    def test_paid_rewrite_flushes_all_layers(self):
        # A deliberately ambiguous initial draft, nearly perfect delayed sensor.
        p = np.zeros((1,64))
        p[0,[0,1]] = [.52,.48]
        solver = Solver(p,np.eye(64),self.g.cost,self.token,[True])
        calls = []
        def read():
            self.assertEqual(calls,["packet"])
            calls.append("paid")
            return 1
        def attempt(m):
            calls.append("packet")
            return True
        r = execute(solver.pre(epoch=1),0,0,self.g.decoder,attempt,read,True,64)
        self.assertEqual(r["code"],1)
        self.assertEqual(r["committed"],0)
        self.assertEqual(calls.count("paid"),1)
        self.assertLessEqual(sum(r["levels"]),1)
        self.assertLessEqual(len(r["events"]),4)
        for m,out in enumerate(r["outputs"]):
            np.testing.assert_array_equal(out,self.tiers[m][r["levels"][m],1])

    def test_rejected_read_has_no_sensor_effect(self):
        p = np.zeros((1,64))
        p[0,[0,1]] = [.52,.48]
        sol = Solver(p,np.eye(64),self.g.cost,self.token,[True])
        calls = []
        def deferred():
            calls.append("read")
            return 1
        def guard(action,*_):
            return -1 if action==5 else action
        with self.assertRaisesRegex(ArithmeticError,"protocol action rejected"):
            execute(sol.pre(epoch=1),0,0,self.g.decoder,lambda _:True,deferred,True,64,guard=guard)
        self.assertEqual(calls,[])

    def test_lock_prevents_invalid_repair(self):
        p = np.zeros((1,64))
        p[0,[0,16]] = [.52,.48]
        for lock in (False,True):
            solver = Solver(p,np.eye(64),self.g.cost,self.token,[lock])
            r = execute(solver.pre(epoch=1),0,0,self.g.decoder,lambda _:True,lambda:16,lock,64)
            self.assertEqual(self.token[r["code"]],0 if lock else 1)

    def test_richer_reader_called_once(self):
        from calibration import run_refined
        calls = []
        def read():
            calls.append(1)
            return self.tiers[0][2,37]
        law = np.c_[.85*np.eye(64),np.full(64,.15)]
        result = run_refined(self.g,[1.]*4,1,np.zeros(32),0,read,law,lambda _:True)
        self.assertEqual(calls,[1])
        self.assertEqual(result["code"],37)
        self.assertEqual(result["events"][0][0],"packet")

    def test_four_sensor_callback(self):
        from commit_hia import reference
        from four import run_four
        initial = [None,np.zeros(32),np.zeros(36),np.zeros(108)]
        law = np.c_[.85*np.eye(64),np.full(64,.15)]
        events = []
        def delayed():
            self.assertEqual(events,["packet"])
            events.append("read")
            return self.tiers[0][2,37]
        def service(m):
            events.append("packet")
            return True
        r = run_four(self.g,1.,initial,0,delayed,law,service,guard=reference)
        self.assertEqual(r["code"],37)
        self.assertEqual(events.count("read"),1)
        initial[0] = np.zeros(32)
        with self.assertRaises(ValueError):
            run_four(self.g,1.,initial,0,delayed,law,service)

    def test_absent_reader_is_never_called(self):
        from bridge import run_one
        from calibration import run_refined
        def fail():
            self.fail("unapproved read")
        law = np.full((64,65),1/65)
        args = [0,np.zeros(32),1,fail,law,lambda _:False]
        for fn,extra in [(run_one,[]),(run_refined,[[1.]*4])]:
            result = fn(self.g,*extra,*args,locked=True,read_fee=1.)
            self.assertTrue(all(x[0]=="packet" for x in result["events"]))


if __name__ == "__main__":
    unittest.main()
