import unittest
from fractions import Fraction as F
from itertools import product
from random import Random
from ..direct_poll_tree.optimize import build
from .hull import frontier,add,all_prices,choose,ratio,witness,slopes,optimum


def literal(node):
    options = [(node.bill,node.weight*v) for v,j in node.outcomes]
    if node.children:
        for seq in product(*(literal(n) for n in node.children.values())):
            options.append(tuple(map(sum,zip(*seq,strict=True))))
    return options


class Checks(unittest.TestCase):
    def test_sums(self):
        rng = Random(20261225)
        for _ in range(100):
            raw = [[(rng.randrange(16),rng.randrange(-10,16)) for i in range(5)] for j in range(3)]
            expected = frontier([tuple(map(sum,zip(*triplet,strict=True))) for triplet in product(*raw)])
            self.assertEqual(add([frontier(r) for r in raw]),expected)

    def test_equal_slopes(self):
        h = [(0,0),(3,6),(5,8)]
        self.assertEqual(add([h,h]),[(0,0),(6,12),(10,16)])
        self.assertEqual(frontier([(1,2),(0,0),(0,-1),(2,4),(3,5),(4,5)]),
                         [(0,0),(2,4),(3,5)])

    def test_prices(self):
        rng = Random(20261225)
        for rep in range(50):
            samples = []
            for i,j in product((0,1),repeat=2):
                tape = [(("poll",0,2),[(0,0,0,0)],i),
                        (("poll",1,i),[(i,2+i,1,1)],j),
                        (("assign",2,j),[(j,6+i+j,2,2),(rng.randrange(-10,40),6+i+j,2,3)],None)]
                samples.append((rng.randrange(1,5),tape))
            tree,nodes,_ = build(samples)
            h = all_prices(tree,nodes)
            raw = literal(tree)
            self.assertEqual(h,frontier(raw))
            for p in {F(0),F(1),F(13,20),*slopes(h)}:
                c,g = choose(tree,nodes,p)
                self.assertEqual(g-c*p,optimum(raw,p))
                w = witness(tree,nodes,samples,p,h)
                self.assertEqual(w["mean"]*tree.weight,g-c*p)
            steps = ratio(tree,nodes,h)
            self.assertEqual(steps[-1][0],max([F(0)]+[F(g,c) for c,g in raw if c]))


if __name__=="__main__":
    unittest.main()
