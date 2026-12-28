from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase,main

from nine_budget import ARMS,BASIS,certificate,check_witness,load,matrix,read_sources,serialize,solve,standalone,verify


class BudgetTest(TestCase):
    def test_snapshot(self):
        self.assertEqual(serialize(),Path(__file__).with_name("nine_budget.json").read_bytes())

    def test_dual_and_primal(self):
        r=read_sources()
        for group in BASIS:
            m=matrix(r,group)
            c=certificate(r,group)
            p,y,u=(c[k] for k in ("relaxation_primal","dual","ceiling"))
            for change in (-1,1):
                with self.assertRaises(ValueError):
                    check_witness(m,p,y,u+change*F(1,10**45))
            broken={k:dict(row) for k,row in m.items()}
            key=next(iter(y))
            omitted=next(a for a in ARMS if a not in p)
            broken[key][omitted]+=10/y[key]
            with self.assertRaisesRegex(ValueError,"dual"):
                check_witness(broken,p,y,u)

    def test_charge(self):
        r=read_sources()
        a="analytic_terminal"
        cost=F(1,20000)
        ok,left=standalone(r,a,cost)
        self.assertTrue(ok)
        self.assertTrue(all(t["calls"]==0 for t in left.values()))
        self.assertFalse(standalone(r,a,F(13,250000))[0])
        for x in (-cost,0.,True):
            with self.assertRaises(ValueError):
                standalone(r,a,x)

    def test_exact_system(self):
        self.assertEqual(solve([[0,2],[3,1]],[1,1]),[F(1,6),F(1,2)])
        with self.assertRaises(ValueError):
            solve([[0,0],[3,1]],[1,1])

    def test_evidence_not_relabelled(self):
        b=load("NINE_RESULT_SUMMARY.public")
        d=load("NINE_HOLDOUT_DESIGN")
        s=load("PAIRED_STATISTICS")
        s["summaries"][0]["finite_sample_inequalities_pass"]=True
        with self.assertRaises(ValueError):
            verify(b,d,s)
        s=load("PAIRED_STATISTICS")
        b["empirical_baseline_comparisons"].pop()
        with self.assertRaises(ValueError):
            verify(b,d,s)

    def test_mixture_has_more_tail_loss_than_mean_risk(self):
        # Half constant zero loss, half constant one. Worst 5% is one, not 1/2.
        def cvar(values):
            return min(t+20*sum(max(0,x-t) for x in values)/F(len(values)) for t in values)
        self.assertEqual(cvar([0,1]),1)
        self.assertEqual((cvar([0])+cvar([1]))/2,F(1,2))


if __name__=="__main__":
    main()
