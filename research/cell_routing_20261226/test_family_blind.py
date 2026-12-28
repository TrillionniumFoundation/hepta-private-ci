"""Post hoc counting check under a uniform independent row law, conditioning on row zero."""
from collections import Counter
from itertools import permutations,product
import unittest

from context_family import infer_family


def exact_counts():
    choices=list(permutations(range(4)))
    tally=Counter()
    for free in product(choices,repeat=3):
        table=(choices[0],)+free
        model,trace,kind=infer_family(4,lambda i,j:table[i][j])
        if not model:
            tally["reject"]+=1
            continue
        if len(trace)!=10:
            raise ValueError("query count")
        errors=sum(model(i,j)!=table[i][j] for i,j in product(range(4),repeat=2))
        tally[kind,errors]+=1
    return tally


class ExactRows(unittest.TestCase):
    def test_four(self):
        expected={"reject":13632}
        for kind,multiple in (("elementary",6),("cyclic",18)):
            for j,n in enumerate((1,3,3,1)):
                expected[kind,2*j]=n*multiple
        self.assertEqual(exact_counts(),expected)


if __name__=="__main__":
    unittest.main()
