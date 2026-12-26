from unittest import TestCase
from unittest.mock import patch

from ..direct_process.test_process import sample
from ..direct_tree.replay import Board,Prefix,replay
from .policy import (CAPACITIES,DELAYS,STAR,TREE,Star,Tree,bounds,choose,star_cost,tree_cost)
from .replay import SCENARIOS,event,schedule


class Policy(TestCase):
    def test_rejected(self):
        cases = [None,Star((),()),Tree((171,)*6,(110,)*3,(60,)*3),
                 Tree((171,)*7,(110,)*2,(60,)*3),Tree((171,)*7,(110,)*3,(300,)*3)]
        for view in cases:
            with self.assertRaises(ValueError):
                choose(view,1,0,True)
        for k,b in ((0,1),(1,-1),(1.,1)):
            with self.assertRaises(ValueError):
                choose(cases[0],k,b,True)

    def test_tie(self):
        lengths = (200,)*7
        # k=1. Compute a tie by increasing one observed trunk width by at most four.
        h = (240,220,220)
        q = (60,60,60)
        gap = star_cost(lengths,1,0)-tree_cost(lengths,(h,q),1,0)
        self.assertGreater(gap,0)
        x = (h[0]+gap%5,*h[1:])
        view = Tree(lengths,x,q)
        for lazy in (True,False):
            self.assertEqual(choose(view,1,gap//5,lazy)[0],STAR)
            self.assertEqual(choose(view,1,gap//5-1,lazy)[0],TREE)

    def test_shortcut(self):
        view = Star(((1,bytes(180)),)*7,(bytes(27),)*7)
        with patch(__package__+".policy.recompress",side_effect=AssertionError("unexpected work")):
            self.assertEqual(choose(view,7,0,True),(STAR,"lower"))
            self.assertEqual(choose(view,1,0,True),(TREE,"upper"))

    def test_reference(self):
        history = [[] for _ in range(8)]
        boards = [Board(Prefix(t,w,history),5,None,None) for t,w in enumerate(sample(),1)]
        prior,_ = replay(boards)
        inputs = [event(v,prior) for v in boards]
        for ev in inputs:
            for k in CAPACITIES:
                for b in DELAYS:
                    x,y = ev.views
                    self.assertEqual(choose(x,k,b,True)[0],choose(y,k,b,True)[0])
        for k,b in SCENARIOS:
            result,_ = schedule(inputs,prior["credits"],k,b,5)
            self.assertEqual(result["mask"]&1,0)
            self.assertLessEqual(result["cost"]-result["oracle"],result["bound"])
