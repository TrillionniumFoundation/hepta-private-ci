from itertools import product
import json
import unittest

import numpy as np

from prefix import HERE
from retail_pointer import context, tokens
from switch_fit import BITS, UNNAMED, prefer, select, signals
from switch_eval import cube, frozen


class TestSwitch(unittest.TestCase):
    def test_signals(self):
        row = dict(order_id="0", items=[
            dict(product_id="1", item_id="A", price=3, options={"size":"orange"}, name="Desk Lamp"),
            dict(product_id="2", item_id="B", price=4, options={"size":"large"}, name="Desk Fan")])
        self.assertEqual(signals(context(row, (tokens("large desk fan"),))), 15)
        self.assertEqual(signals(context(row, (tokens("nothing"),))), 0)
        self.assertEqual(signals(context(row, (tokens("desk"),))), 4)
        self.assertEqual(signals(context(row, (tokens("large desk quiet fan"),))), 13)

    def test_cube(self):
        outcomes = list(product(range(3), (False,True), (False,True)))
        for obs in product(outcomes, repeat=3):
            q = cube(obs, 3)
            for mask in range(8):
                brute = all(b if (mask >> j) & 1 else a for j,a,b in obs)
                self.assertEqual(brute, q is not None and mask & (q[0] | q[1]) == q[0])
        self.assertIsNone(cube((),1))

    def test_masks(self):
        self.assertEqual(len(set(map(tuple, BITS))), 65536)
        for i in range(16):
            self.assertEqual(BITS[UNNAMED,i], int(not i & 2))
        self.assertEqual(prefer(np.array([4,1,4,4,6]), np.array([3,1,2,2,0]),
                                np.array([True,True,True,True,False])), 2)

    def test_switch_optimization(self):
        a = np.zeros((2,4,16), dtype=np.int32)
        a[:,2,:3] = [[2, -1, 1], [-1, 3, 1]]
        a[:,3,:3] = [1,1,4]
        plans = select(a)["plans"]
        self.assertEqual(plans["protected"]["mask"], 3)
        self.assertEqual(plans["free"]["mask"], 7)

    def test_trained(self):
        for v in frozen():
            self.assertEqual(select(np.asarray(v["stats"], dtype=np.int32))["plans"], v["plans"])
        z = json.loads((HERE/"switch_results.json").read_bytes())
        self.assertFalse(z["primary_pass"])
        self.assertEqual(z["ceilings"]["any_retain"]["hits"], 209)
        self.assertEqual(z["observed"]["singles"]["work"], 6692)


if __name__ == "__main__":
    unittest.main()
