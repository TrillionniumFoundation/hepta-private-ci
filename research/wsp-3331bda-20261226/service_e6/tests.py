"""Exhaustive finite tests of the mandatory-service reduction."""
import sys
sys.dont_write_bytecode = True
import unittest
from itertools import product
import service as s
from service import F, ex, risk, worlds
from oracle import Graph, S


def tiny(q,p0,p1,p2):
    masks = [[True,True,False,False,True,True]]+[[True,False,False,False,True,True]]*2
    f1,f2=F(1,40),F(1,7)
    edges = [[None,[(q,1,f1),(1-q,2,f2)],None,None,None,None],[None]*6,[None]*6]
    graph = dict(n=3,masks=masks,edges=edges)
    keys=[(0,F(0)),(1,f1),(2,f2)]
    aug=dict(keys=keys,index={key:i for i,key in enumerate(keys)},edges=edges)
    return Graph([0,1,1],graph,[p0,p1,p2],aug,bytes([1,4,5]),bytes([4,4,5]),b"",b"")


class Controls(unittest.TestCase):
    def test_all_legal_actions_vs_posterior_reduction(self):
        for q in (F(0),F(1),F(13,53)):
            g=tiny(q,F(1,2),F(1,17),F(49,50))
            for eta in (F(-1),F(0),F(1),F(1001,1000),F(3)):
                options=[g.score(bytes(actions)) for actions in product((1,4,5),(4,5),(4,5))]
                optimum=max(risk.support_value(p,eta) for p in options)
                act=s.service_policy(g,eta)
                self.assertEqual(g.score(act)["completion"],1)
                self.assertEqual(risk.support_value(g.score(act),eta),optimum)

    def test_mixed_law_exhaustive(self):
        graphs = [tiny(F(1,3),F(2,5),F(1),F(0)),tiny(F(3,5),F(1,2),F(1,100),F(99,100))]
        options=[[g.score(bytes(actions)) for actions in product((1,4,5),(4,5),(4,5))] for g in graphs]
        truth=max(worlds.pool(z,F(1))["J"] for z in product(*options))
        cert,eta=s.upper(graphs)
        lower,upper=s.interval(cert)
        self.assertLessEqual(lower,truth)
        self.assertGreaterEqual(upper,truth)
        self.assertLess(upper-lower,F(1,100000))
        self.assertTrue(-1<=eta<=3)

    def test_fail_closed_on_zero_probability_history(self):
        g=tiny(F(1),F(1,3),F(1),F(0))
        self.assertEqual(s.prove_service(g,bytes([1,4,5])),2)
        with self.assertRaises(AssertionError):
            s.prove_service(g,bytes([1,4,0]))
        with self.assertRaises(AssertionError):
            s.prove_service(g,bytes([1,4,3]))
        g.forced=bytes([0,4,5])
        with self.assertRaises(AssertionError):
            s.answer_graph(g,True)

    def test_distinct_terminal_controls(self):
        g=tiny(F(1,3),F(1),F(1),F(0))
        full=s.service_policy(g,F(1))
        locked=s.service_policy(g,F(1),True)
        self.assertEqual(full[0],5)
        self.assertNotEqual(locked[0],5)
        self.assertGreater(g.score(full)["mean"],g.score(locked)["mean"])

    def test_original_actor_cross_law_replay(self):
        p=worlds.sample(70423,1,"new_service")[0]
        base=s.build(p,s.OWN)
        acts=s.make_choices(base,F(1))
        nominal=s.context.load_independent(ex.codec.decode(ex.E6)["nominal_raw"],31)
        alt=s.build(p,nominal,False)
        self.assertEqual(base.binding,alt.binding)
        for a in acts.values():
            self.assertEqual(alt.score(a)["completion"],1)
            self.assertGreater(s.prove_service(alt,a),0)


if __name__=="__main__":
    unittest.main()
