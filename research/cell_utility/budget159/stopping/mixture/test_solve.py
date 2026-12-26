from fractions import Fraction as F
from unittest import TestCase
from ...dominance.bounds import DEN
from ..incremental.test_pool import pmf,Direct
from .pool import compile_laws,mix
from .solve import solution,affordable,grid,random_bits,crossings


class Verify(TestCase):
    def test_pure_and_floor(self):
        # Same mean as parent with lower calls, another point is strictly dominated.
        b = {i:[(0,pmf([F(x)],[1],F(c)))] for i,(x,c) in enumerate(((0,3),(0,1),(-1,2)))}
        r = solution(*compile_laws(b))
        self.assertEqual((r["crossings"],r["pure_strict"],r["strict"][:3]),(0,1,(1,1,0)))

    def test_non_linear_risk(self):
        # Pure lower tails both average zero, but each places the worst mass differently.
        b = {0:[(0,pmf([F(-1),F(1)],[1,39]))],1:[(0,pmf([F(0)],[1]))]}
        rows,boxes = compile_laws(b)
        h = mix(rows[0],rows[1],F(1,2))
        risk = h["pooled_CVaR95"]
        self.assertTrue(risk[0]<=F(1,4)<=risk[1])
        self.assertGreater(risk[0],max(row["pooled_CVaR95"][1] for row in boxes.values()))

    def test_grid(self):
        for p in (F(0),F(1,4),F(1),F(7,8)):
            n = 1<<random_bits(p)
            self.assertEqual(F(sum(affordable(p,i) for i in range(n)),n),p)
        self.assertEqual(grid(F(2,3),3),F(5,8))
        self.assertEqual(grid(F(2,3),3,True),F(3,4))

    def test_profitable_mixture(self):
        # Tie to a stable tail atom. Lower mean option saves enough calls to win.
        b = {i:[(0,pmf([F(-1),F(1)],w,F(c)))]
             for i,(w,c) in enumerate((([2,2],150),([1,3],120),([3,1],1)))}
        rows,boxes = compile_laws(b)
        self.assertEqual(crossings(*boxes.values()),(F(1,2),F(1,2)))
        result = solution(rows,boxes)
        self.assertEqual(result["strict"][:3],(1,2,F(1,2)))
        self.assertEqual(result["upper"],result["strict"][-1]["J"][0])

    def test_small_mass(self):
        b = {0:[(0,pmf([F(-1),F(1)],[1,DEN**2]))],
             1:[(0,pmf([F(-2),F(0)],[1,19]))]}
        rows,_ = compile_laws(b)
        for t in (F(),F(1,2),F(7,43),F(1)):
            out = mix(rows[0],rows[1],t)
            law = {v:p*weight for group,weight in zip(b.values(),(1-t,t))
                   for v,p in group[0][1]["payoff"].items()}
            truth = Direct.metrics(law,F(3,2),1)
            for k,v in truth.items():
                self.assertTrue(out[k][0]<=v<=out[k][1])
