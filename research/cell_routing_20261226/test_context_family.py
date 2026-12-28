"""Exact score and family checks. No floating tolerance in correct-label comparisons."""
from itertools import product
import unittest

from context_family import Cyclic,D,cap,infer_family,row,tasks
from context_reference import scores
from test_context_active import labelled


def certify(v):
    labels=tuple(range(v))
    f=Cyclic(labels,labels,labels).model()
    minimum=None
    for i,j in product(range(v),repeat=2):
        a,b=row(v,i,0),row(v,j,2)
        numeric=scores(f.weights,v,4,i,j)
        exact=[sum(u*t*z for u,t,z in zip(a,b,row(v,k,1),strict=True)) for k in labels]
        if numeric!=[x/D**3 for x in exact]:
            raise ArithmeticError("rounding")
        y=(i+j)%v
        gap=exact[y]-max(x for k,x in enumerate(exact) if k!=y)
        if gap<=0:
            raise ArithmeticError("no separation")
        minimum=gap if minimum is None else min(gap,minimum)
    return minimum


class FamilyTest(unittest.TestCase):
    def test_all_scores(self):
        for v in (4,8,16):
            self.assertGreater(certify(v),0)

    def test_fixed_origin(self):
        for v in (4,8):
            for table in labelled(v):
                model,trace,kind=infer_family(v,lambda x,y:table[x,y])
                self.assertEqual(kind,"elementary")
                self.assertLessEqual(len(trace),cap(v))
                self.assertTrue(all(model(*x)==z for x,z in table.items()))

    def test_changed_coordinates_and_wrong_groups(self):
        for v in (4,8,16):
            for index in range(6060,6092):
                for name,table in tasks(v,index).items():
                    if name=="rowwise":
                        continue
                    events=[]
                    def ask(a,b):
                        events.append((a,b))
                        return table[a,b]
                    model,trace,kind=infer_family(v,ask)
                    self.assertEqual(events,list(trace))
                    self.assertLessEqual(len(events),cap(v))
                    if name in ("dihedral","product") and v>4:
                        self.assertIsNone(model)
                    else:
                        self.assertEqual(kind,"cyclic" if name=="cyclic" else "elementary")
                        self.assertTrue(all(model(*x)==z for x,z in table.items()))

    def test_inconsistent(self):
        for v in (4,8,16):
            table=tasks(v,7290)["cyclic"]
            model,trace,_=infer_family(v,lambda x,y:table[x,y])
            key=next(k for k in table if k not in trace)
            table[key]=(table[key]+1)%v
            new,again,_=infer_family(v,lambda x,y:table[x,y])
            self.assertEqual((new,again),(model,trace))
            self.assertNotEqual(model(*key),table[key])
            with self.assertRaises(ValueError):
                infer_family(v,lambda x,y:True)


if __name__=="__main__":
    unittest.main()
