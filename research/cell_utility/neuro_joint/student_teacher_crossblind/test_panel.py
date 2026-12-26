from collections import Counter
from itertools import product
import unittest
from unittest.mock import patch

from . import act as a,peer as u,score as s


class Service(unittest.TestCase):
    def test_all_observations(self):
        heads=[(1,-1,1,-1),(-1,-1,1,-1),(0,0,0,0)]*2
        refs={name:dict(signs=row) for name,row in zip(a.ROLES,heads,strict=True)}
        for cue,props in product(range(5),range(64)):
            if (props&7).bit_count() not in (1,2):
                continue
            view=bytes([cue,props])
            for prior in ([],[1],[9],[9,1],[27],[3],[11]):
                local=[] if not prior else prior[:1]
                wanted,signal,shared=a.centralized(view,local,prior,refs)
                individual=u.update([u.reading(x) for x in local])
                got,value=u.process(cue,props,shared,individual,heads)
                self.assertEqual((got,value),(wanted,signal))

    def test_integrity(self):
        with self.assertRaises(ValueError):
            u.update([16,-16])
        with self.assertRaises(ValueError):
            u.reading(0)

    def test_no_reveal(self):
        with patch.object(a.Path,"read_bytes",return_value=b"{}"), \
                patch.object(a,"run",return_value=({"extra":1},b"",{})), \
                patch.object(s,"open_goals",side_effect=AssertionError("too early")):
            with self.assertRaises(ValueError):
                s.score(True,None)

    def test_grid(self):
        self.assertLess(s.threshold(Counter({0:100})),0)
        self.assertGreater(s.threshold(Counter({1:1000})),0)
        self.assertEqual(s.threshold(Counter({-36:100})),-s.GRID)
        self.assertEqual(s.difference(Counter(mix0=1,mix1=2,mix2=3,claude=2),"claude"),0)
