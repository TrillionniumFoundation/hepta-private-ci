from unittest import TestCase
from . import train as t


class Deployment(TestCase):
    def test_membership(self):
        groups = t.split(t.m.orders()[0])
        data = [tuple(1280+int(i==j) for j in range(126)) for i in range(48)]
        class Sum:
            aggregate = staticmethod(t.n.reference)
        requests = []
        actual = t.reduction(data,groups,128,Sum(),requests)
        self.assertEqual(len(requests),3)
        self.assertEqual(actual["points"],3)
        for block in groups:
            self.assertEqual({t.choices(actual)[i] for i in block},{min(block)})

    def test_independent_fit_roles(self):
        self.assertEqual(t.FIT,{"all":"all","first":"last","last":"first"})
        self.assertTrue(t.identity())
