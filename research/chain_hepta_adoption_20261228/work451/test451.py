"""Synthetic checks of the offline arithmetic. No examples, models or network."""
import math
import runpy
import unittest
from fractions import Fraction as F
from pathlib import Path

v=runpy.run_path(str(Path(__file__).with_name("verify451.py")))

def constant_score(c):
    g=[512*c]*46+[33*c,53*c]
    return dict(groups=g,means=[c]*370,n=23638,nll=sum(g)/23638)

class Trial(unittest.TestCase):
    def test_tie_selection(self):
        self.assertEqual(v["first_validation_minimum"]([[0,4],[100,2],[200,2],[300,3],[400,2]]),100)
    def test_group_weights(self):
        x=constant_score(3)
        x["means"][-2:]=[2,5]
        x["groups"][-2:]=[66,265]
        x["nll"]=sum(x["groups"])/23638
        s=v["batch_summary"](x)
        self.assertEqual(s["complete_nll"],3)
        self.assertEqual(s["tails_nll"],331/86)
        self.assertEqual(s["chapter_nll_from_block_means"],[(174*64*3+66)/11169,(194*64*3+265)/12469])
        self.assertEqual(s["max_group_mean_discrepancy"],0)
    def test_all_admissible_cross_group_splits(self):
        a,b=[0]*48,[0]*48
        a[21]=4
        b[21]=5
        a[1]=7
        b[45]=3
        limits=v['independent_chapter_bounds'](a,b)
        for i in range(5):
            for j in range(6):
                for (low,high),t in zip(limits,[F(7+i-j,11169),F(-3+4-i-5+j,12469)]):
                    self.assertTrue(F(low)<=t<=F(high))
    def test_left_minus_right(self):
        x,y=constant_score(4),constant_score(2)
        a,b=({"score":v["batch_summary"](z)} for z in (x,y))
        d=v['delta'](a,b,{"test":x},{"test":y})
        self.assertEqual(d["overall"],2)
        self.assertEqual(d["full_block_signs"],dict(positive=368,zero=0,negative=0))
        self.assertEqual(d["tail_signs"]["positive"],2)
    def test_extending_seed(self):
        s=v["schedule"]
        x=s(2931,400)
        self.assertEqual(x,s(2931,1200)[:3200])
        self.assertEqual(v["tape"](x),"e46b479ca5c6ca43020488ce7f1371985ab09ea4c56916fa8650f84b890817e1")
    def test_boundary_overlap(self):
        row,t=v['support']([0,1,0,12001-65,12001-64])
        self.assertEqual(row['visits'],320)
        self.assertEqual(row['seen'],193)
        self.assertEqual(t[0][-1],1)
        self.assertEqual(t[1][0],1)
        self.assertEqual(t[0][1],3)

if __name__=='__main__':
    unittest.main()
