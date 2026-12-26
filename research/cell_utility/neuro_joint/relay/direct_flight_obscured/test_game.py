from fractions import Fraction as F
from unittest import TestCase
from .matrix import play,dot
from .tree import alternatives,best,concealed,revealed
from .game import solve,transfer,replay,consume,confirm,pack


class Finite(TestCase):
    def test_small(self):
        for y in ((),(12,),(15,),(12,12),(12,15),(15,12),(15,15)):
            for clock in (False,True):
                rows = [replay(y,clock,m)[0] for m in range(1<<((3**len(y)-1)//2))]
                solution = solve(y,clock)
                self.assertEqual(solution["upper"],solution["lower"])
                self.assertEqual(solution["upper"],play(rows)[0])
                prior = solution["prior"]
                self.assertEqual(min(dot(r,prior) for r in rows),solution["lower"])

    def test_single(self):
        row = solve((12,),False)
        # Guess purchase with probability 1/6. If every open gate is
        # independent, expected regret is 5/2 times that probability.
        self.assertEqual(row["lower"],F(5,12))
        self.assertEqual(row["reference"]["asks"],(F(1,12),F(1,12)))

    def test_difference(self):
        y = (15,12)
        hidden = solve(y,False)
        known = solve(y,True)
        self.assertEqual(hidden["lower"],F(8,5))
        self.assertEqual(known["upper"],F(27,20))
        self.assertEqual(transfer(hidden,len(y),y),hidden["reference"])

    def test_separation(self):
        y = (12,15,12)
        scenarios = alternatives(len(y))
        for clock,fn in ((False,concealed),(True,revealed)):
            for k in range(len(scenarios)):
                prior = [F(j==k) for j in range(len(scenarios))]
                row,bits = best(fn(y,scenarios),prior,len(y),clock)
                if clock or len(set(scenarios[k]))==1:
                    self.assertEqual(row[k],0)
                else:
                    self.assertGreater(row[k],0)
                self.assertEqual(replay(y,clock,bits)[0],row)

    def test_protocol(self):
        frame = pack(2,True,2,11)
        code,echo = consume(frame,2,True,2)
        self.assertEqual(code,11)
        confirm(2,echo)
        for raw in (frame[:-1],frame+b"x",frame[:-1]+bytes([16])):
            with self.assertRaises(ValueError):
                consume(raw,2,True,2)
        with self.assertRaises(ValueError):
            confirm(1,echo)
        with self.assertRaises(ValueError):
            consume(frame,2,False,2)
