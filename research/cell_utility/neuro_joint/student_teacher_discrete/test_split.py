from itertools import product
from unittest import TestCase

from . import split as s


class Branch(TestCase):
    def test_price(self):
        c=s.c
        rows=[[c.Option(0,i*c.BUDGET//10,(i+j)*c.G,i) for i in range(7)] for j in range(5)]
        rows[2].append(c.Option(0,2*c.BUDGET//10,7*c.G,20))
        parent=s.reprice(rows,0,250*c.P)
        parts=dict(s.split(parent,0))
        for path in product(*rows):
            if sum(item.risk for item in path)>c.BUDGET:
                continue
            child=parts[path[1].code]
            self.assertLessEqual(sum(x.score for x in path)*c.UNIT,child.hi)
            self.assertLessEqual(child.hi,parent.hi)
        self.assertEqual(len(parts),7)
