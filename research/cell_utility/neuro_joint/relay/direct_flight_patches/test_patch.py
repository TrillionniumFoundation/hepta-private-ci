from itertools import product
from unittest import TestCase
from ..direct_flight_regret.game import partition,scenarios,symbol
from .bounds import frontier,dominates
from .wire import transmit,receive,decision,install
from .score import replay,fit


class Safety(TestCase):
    def test_frontier(self):
        # Same two observations in both deployments. The first can only
        # be skipped or asked, with one follow-up for each possible label.
        rows = [[(1,3,2,15),(2,6,2,27)],[(1,3,2,9),(2,6,2,21)]]
        for cut,clock in product((12,15),(True,False)):
            sample = [x for row in rows for x in scenarios(row,cut)]
            tree = partition(sample,clock)
            exact = frontier(tree,clock,[0,0])
            raw = set()
            for first,no,response,ok in product((0,1),repeat=4):
                path = (symbol(1,3,2,0,clock),)
                table = [path] if first else []
                follow = (1,2) if first else (0,)
                for j in follow:
                    if not (no,response,ok)[j]:
                        table.append(path+(symbol(2,6,2,j,clock),))
                edits = tuple(table)
                score = replay(sample,clock,edits)[0]
                width = install(edits,clock,1)-7
                raw.add((score,width))
            expected = {x for x in raw if not any(y!=x and dominates(y,x) for y in raw)}
            self.assertEqual(expected,{(g,w) for g,w,p in exact})
            fit(rows,clock,cut)

    def test_transport(self):
        # First quote is a pair by default. Revoke the next pair.
        table = ((7,17),)
        self.assertTrue(decision((7,),table))
        self.assertFalse(decision((7,17),table))
        self.assertEqual(install(table,True,1),11)
        raw = transmit(table,True,1)
        for j in range(len(raw)):
            with self.assertRaises(ValueError):
                receive(raw[:j],True,1)
        with self.assertRaises(ValueError):
            receive(raw,True,2)
        with self.assertRaises(ValueError):
            receive(raw,False,1)
        with self.assertRaises(ValueError):
            transmit(((7,13),),True,1)
        self.assertEqual(install((),False,1),7)

    def test_receipts_reset(self):
        observations = [(1,6,2,24),(2,3,2,15),(3,3,2,18)]
        branch = lambda bits: replay([(observations,bits,(1,1,1,1))],True,None)
        self.assertEqual(branch((0,1,1))[1][0],1)
        self.assertEqual(branch((1,0,1))[1][0],2)
        self.assertEqual(branch((1,1,1))[1][0],3)
