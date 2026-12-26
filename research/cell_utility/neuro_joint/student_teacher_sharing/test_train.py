from unittest import TestCase
from . import train as t


class Partition(TestCase):
    def test_population(self):
        for label,order in t.permutations().items():
            for n in t.d.SIZES:
                groups = list(t.groups(order,n))
                self.assertEqual(len(groups)*n,48)
                self.assertEqual(len(set(sum(groups,()))),48)
                self.assertEqual(t.length("fixed_group",n)*n,2048)
                for group in groups:
                    kinds = {t.d.source(j)[0] for j in group}
                    if label=="homogeneous":
                        self.assertEqual(len(kinds),1)
                    if label=="mixed":
                        self.assertEqual(len(kinds),min(n,3))

    def test_atomic_groups(self):
        rows = [tuple([x]*126) for x in range(5)]
        self.assertEqual(t.n.winner(t.n.reference(rows)),0)
        self.assertEqual(t.n.reference(rows),tuple([10]*126))

    def test_ledger(self):
        self.assertTrue(t.identity())
