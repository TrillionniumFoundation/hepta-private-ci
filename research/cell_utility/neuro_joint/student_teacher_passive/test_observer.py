from random import Random
from unittest import TestCase

from . import observer as o


class Observation(TestCase):
    def test_permissions(self):
        for mode in o.MODES:
            self.assertRaises(ArithmeticError,o.Collector,mode,False,True)
        self.assertRaises(ArithmeticError,o.Collector,o.FEEDBACK,True,False)
        collector = o.Collector(o.TRAJECTORY,True,False)
        self.assertRaises(ArithmeticError,collector.receive,o.SUCCEEDED)
        collector.start()
        self.assertRaises(ArithmeticError,collector.receive,o.SUCCEEDED)
        self.assertRaises(ArithmeticError,collector.receive,o.READY)
        collector.receive(o.HIT)
        self.assertEqual(collector.receive(o.READY),o.C)
        self.assertRaises(ArithmeticError,collector.receive,o.SUCCEEDED)
        self.assertRaises(ArithmeticError,collector.counts)

    def test_order(self):
        collector = o.Collector(o.FEEDBACK,True,True)
        for n in range(o.COUNT):
            collector.start()
            self.assertRaises(ArithmeticError,collector.receive,o.FAILED)
            for _ in range(3):
                collector.receive(o.MISS)
            self.assertIsNone(collector.receive(o.READY))
            self.assertRaises(ArithmeticError,collector.receive,o.BLIND)
            self.assertRaises(ArithmeticError,collector.counts)
            result = collector.receive(o.SUCCEEDED if n%2 else o.FAILED)
            self.assertEqual(result,o.B if n%2 else o.S)
        self.assertEqual(collector.counts(),(64,64,0))
        self.assertRaises(ArithmeticError,collector.start)
        collector.revoke()
        self.assertEqual(collector.totals,bytearray(2))
        self.assertRaises(ArithmeticError,collector.counts)
        self.assertRaises(ArithmeticError,collector.start)

    def test_unmodified(self):
        rng = Random("example")
        for k in range(48):
            world = o.o.law.panel.draw(rng,128,k%4)
            before = o.emulate(o.s.Device(world,False),o.Collector(o.TRAJECTORY,True,False))
            after = o.emulate(o.s.Device(world,False),o.Collector(o.FEEDBACK,True,True))
            self.assertEqual(before.cost,after.cost)
            self.assertEqual(before.packet,after.packet[:-1])
            self.assertEqual(before.trace,after.trace[:-1])
            self.assertEqual(before.packet[-1:],o.READY)
