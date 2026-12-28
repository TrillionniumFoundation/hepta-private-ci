"""Exhaustive two-symbol identification, cyclic constraints and orthogonality."""
from itertools import product,combinations
import unittest

from context_reference import scores
from context_tree import factors,generate,compile_tree,basis


class TreeTest(unittest.TestCase):
    def test_every_binary_graph_and_label_assignment(self):
        pairs=list(product(range(2),repeat=2))
        all_maps=set()
        for a,b,c,d in product(range(2),repeat=4):
            all_maps.add((a^c,a^d,b^c,b^d))
        self.assertEqual(len(all_maps),8)
        for n in range(5):
            for mask in combinations(range(4),n):
                for values in product(range(2),repeat=n):
                    cases=[r for r in all_maps if tuple(r[i] for i in mask)==values]
                    data=[(*pairs[k],v) for k,v in zip(mask,values)]
                    if len(cases)==1:
                        x,y=factors(2,data)
                        self.assertEqual(tuple(x[p]^y[q] for p,q in pairs),cases[0])
                    else:
                        with self.assertRaisesRegex(ValueError,"disconnected" if cases else "cycle"):
                            factors(2,data)

    def test_repeated_edges_and_conflict(self):
        lines=[(0,0,1),(1,0,0),(1,1,0)]
        self.assertEqual(factors(2,lines),factors(2,lines[::-1]+lines))
        with self.assertRaisesRegex(ValueError,"cycle"):
            factors(2,lines+[(1,0,1)])
        with self.assertRaisesRegex(ValueError,"edge"):
            factors(2,lines+[(0,2,1)])
        with self.assertRaisesRegex(ValueError,"alphabet"):
            factors(6,[])

    def test_walsh_basis(self):
        for v in (2,4,8,16):
            for a,b in product(range(v),repeat=2):
                x,y=basis(v,[a],1.),basis(v,[b],1.)
                self.assertEqual(tuple(s*t for s,t in zip(x,y)),basis(v,[a^b],1.))
                self.assertEqual(sum(s*t for s,t in zip(x,y)),v if a==b else 0.)

    def test_unseen_combinations(self):
        for v in (2,4,8,16):
            pairs,tree,_,laws=generate(v,80)
            law=laws["group"]
            f=compile_tree(v,[(*c,law[c]) for c in tree])
            for c in pairs:
                y=scores(f.weights,v,v,*c)
                self.assertEqual(y,[float(j==law[c]) for j in range(v)])

    def test_off_family_not_identified_on_tree(self):
        pairs,tree,_,laws=generate(8,83)
        other=laws["rowwise"]
        f=compile_tree(8,[(*c,other[c]) for c in tree])
        errors=0
        for c in pairs:
            y=scores(f.weights,8,8,*c)
            if c in tree:
                self.assertEqual(y[other[c]],1.)
            else:
                errors+=int(not y[other[c]])
        self.assertGreater(errors,0)
        with self.assertRaisesRegex(ValueError,"cycle"):
            compile_tree(8,[(*c,other[c]) for c in pairs])


if __name__=="__main__":
    unittest.main()
