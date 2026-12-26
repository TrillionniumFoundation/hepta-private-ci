from itertools import product
import random
import unittest

from tree_search import optimize, price, validate


class TestTree(unittest.TestCase):
    def test_exhaustive(self):
        rng = random.Random(52826)
        for n in range(2,7):
            sizes = {m:rng.randrange(500) for m in range(1,2**n-1)}
            all_costs = {2:[],3:[],5:[]}
            for tail in product(range(n),repeat=n-1):
                try:
                    p = price([-1,*tail],sizes)
                except ValueError:
                    continue
                for cap,costs in all_costs.items():
                    if p["max_degree"]<=cap:
                        costs.append(p["total"])
            self.assertEqual(len(all_costs[5]),n**(n-2))
            for cap,costs in all_costs.items():
                tree,_ = optimize(n,sizes,cap)
                self.assertEqual(price(tree,sizes)["total"],min(costs))

    def test_missing_or_changed(self):
        with self.assertRaisesRegex(ValueError,"cost table"):
            optimize(3,{1:20,2:30})
        with self.assertRaisesRegex(ValueError,"unreachable"):
            validate([-1,2,1,0])
        with self.assertRaisesRegex(ValueError,"parent"):
            validate([-1,0,0,3])

    def test_balance(self):
        parent = [-1,0,0,1,1,2,2,3]
        _,m,d = validate(parent)
        self.assertEqual(d,[0,1,1,2,2,2,2,3])
        self.assertEqual(m,[255,154,100,136,16,32,64,128])
        r = price(parent,{k:10 for k in range(1,255)})
        self.assertEqual(r["messages"],14)
        self.assertEqual(r["maximum"],30)
        self.assertEqual(r["total"],140)


if __name__=="__main__":
    unittest.main()
