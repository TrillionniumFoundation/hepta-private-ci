from unittest import TestCase
from . import verify as v


class TestGate(TestCase):
    def test_boundary(self):
        for frame,expected in v.n.cases():
            self.assertEqual(v.c.status(frame),expected)
        self.assertEqual(v.c.status(v.n.out_of_scope()),0)

    def test_attempts(self):
        one=[False,True,False,False,False,True]
        empty=[False]*6
        row=v.bill([one,empty])
        self.assertEqual(row["30"]["fallback"],1)
        self.assertEqual(row["sender"]["sender_checks"],8)
        self.assertEqual(row["sender"]["deliveries"],2)
        self.assertEqual(row["sender"]["fallback"],1)
        self.assertEqual(row["retry"]["deliveries"],8)
        self.assertEqual(row["retry"]["ack"],8)
        self.assertEqual(row["sender"]["tx"],v.c.size(16)+v.c.size(30))
        self.assertEqual(row["20"]["fallback"],2)
