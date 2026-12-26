from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import unittest

from .marginal import X,Y,SET,bad_at_stops,bits


class TestMarginal(unittest.TestCase):
    def test_law(self):
        def moments(arm,k):
            return Counter(group for s in arm for group in combinations(s,k))
        self.assertEqual(moments(X,1),moments(Y,1))
        self.assertEqual((moments(X,2)[(4,5)],moments(Y,2)[(4,5)]),(0,0))
        self.assertEqual((moments(X,2)[(4,6)],moments(Y,2)[(4,6)]),(1,0))

    def test_concrete_witness(self):
        p=json.loads(Path(__file__).with_name("marginal.json").read_bytes())
        self.assertEqual(p["development"]["witness"],[])
        r,=p["test"]["witness"]
        self.assertEqual((r["multiplicity"],r["source"],r["bad"]),(1,2,134226198))
        self.assertEqual([bits(r["bad"],bad_at_stops(set(range(1,32)),s)) for s in SET],
                         [0,0,0,1])
        self.assertEqual(p["test"]["two_routes"]["by_session_delta_fifths"],{"0":367,"1":1})
        self.assertEqual(p["test"]["three_routes"]["by_session_delta_fifths"],{"0":368})

    def test_orphan(self):
        with self.assertRaises(ValueError):
            bad_at_stops(set(range(1,32)),(1,4))
