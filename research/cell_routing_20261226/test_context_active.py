"""Exact enumeration of labelled four- and eight-element tables, with withdrawal tests."""
from itertools import permutations,product
import unittest

from context_active import fit_limit,infer,panel,recover
from context_reference import scores


def labelled(v):
    # Keep 0 fixed. Equivalent ordered bases induce the same full operation.
    seen=set()
    for tail in permutations(range(1,v)):
        label=(0,)+tail
        inverse=[label.index(i) for i in range(v)]
        outputs=tuple(label[inverse[x]^inverse[y]] for x,y in product(range(v),repeat=2))
        if outputs not in seen:
            seen.add(outputs)
            yield dict(zip(product(range(v),repeat=2),outputs))


class ActiveTest(unittest.TestCase):
    def test_all_fixed_identity_laws(self):
        for v,count in ((4,1),(8,30)):
            histories=set()
            for table in labelled(v):
                models,trace,reason=infer(v,lambda x,y:table[x,y])
                self.assertIsNone(reason)
                self.assertEqual(len(trace),fit_limit(v))
                histories.add(tuple(trace.items()))
                self.assertEqual({k:models[2](*k) for k in table},table)
                self.assertEqual(recover(v,trace),models[2])
                for key in trace:
                    reduced=dict(trace)
                    del reduced[key]
                    self.assertIsNone(recover(v,reduced))
            self.assertEqual(len(histories),count)

    def test_nontrivial_queries_have_at_most_five_answers(self):
        all_laws=list(labelled(8))
        for x,y in product(range(1,8),repeat=2):
            labels={d[x,y] for d in all_laws}
            self.assertEqual(len(labels),5 if x!=y else 1)

    def test_counterexample_from_missing_observation(self):
        for v in (4,8,16):
            table=panel(v,3000)["group"]
            models,trace,_=infer(v,lambda x,y:table[x,y])
            key=next(x for x in table if x not in trace)
            other=dict(table)
            other[key]=(other[key]+1)%v
            new,again,_=infer(v,lambda x,y:other[x,y])
            self.assertEqual((new,again),(models,trace))
            self.assertNotEqual(new[2](*key),other[key])

    def test_random_relabelling_and_weight_realization(self):
        for v,n in ((4,7),(8,18),(16,41)):
            for i in range(2050,2062):
                law=panel(v,i)["permuted"]
                used=[]
                def ask(p,q):
                    used.append((p,q))
                    return law[p,q]
                models,trace,reason=infer(v,ask)
                self.assertIsNone(reason)
                self.assertEqual(len(used),n)
                self.assertEqual(list(trace),used)
                cp=models[2].model()
                for (p,q),t in law.items():
                    self.assertEqual(models[2](p,q),t)
                    if i==2050:
                        self.assertEqual(scores(cp.weights,v,v,p,q),[float(z==t) for z in range(v)])

    def test_bad_domain_fails(self):
        for x in (False,1.,-1,8):
            with self.assertRaisesRegex(ValueError,"label"):
                infer(8,lambda a,b:x)
        out,_,reason=infer(8,lambda a,b:0)
        self.assertIsNone(out[2])
        self.assertEqual(reason,"nonbijective margins")
        with self.assertRaisesRegex(ValueError,"alphabet"):
            infer(7,lambda x,y:0)


if __name__=="__main__":
    unittest.main()
