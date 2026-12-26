from random import Random
from unittest import TestCase

from . import capture as c


class Capture(TestCase):
    def test_timing_scope(self):
        events = {}
        rng = Random("train")
        for k in range(19):
            w = c.o.law.panel.draw(rng,128,k%4)
            events[k] = c.obs.emulate(c.s.Device(w,False),c.obs.Collector(c.obs.FEEDBACK,True,True))
        report,times = c.bench(events,c.obs.FEEDBACK)
        self.assertEqual(report["frames"],sum(len(v.packet) for v in events.values()))
        self.assertEqual(report["network"],0)
        self.assertEqual(len(times),3)

    def test_late_rejection(self):
        o = c.obs
        collector = o.Collector(o.TRAJECTORY,True,False)
        self.assertRaises(ArithmeticError,c.replay,(o.MISS,o.READY,o.FAILED),collector)
        self.assertRaises(ArithmeticError,c.replay,(o.MISS,),o.Collector(o.FEEDBACK,True,True))
