from unittest import TestCase

from . import telemetry as t


class Monitor(TestCase):
    def test_arrival_window(self):
        self.assertEqual(t.arrivals([(2,7),(7,4),(8,9),(8,5),(12,10)],5),
                         dict(max_frame=10,peak_window_bytes=24,peak_window_frames=3))
        self.assertEqual(t.arrivals([])["max_frame"],0)
        self.assertEqual(t.arrivals([(1,2),(3,5)],2)["peak_window_bytes"],5)

    def test_restore(self):
        calls = t.p.worker,t.p.reduce,t.m.Trial.ask
        sample = t.Meter()
        try:
            with sample.patch():
                self.assertNotEqual(t.p.reduce,calls[1])
        finally:
            sample.region.close()
        self.assertEqual(calls,(t.p.worker,t.p.reduce,t.m.Trial.ask))

    def test_inbound(self):
        for n in range(1,17):
            for i in range(n):
                plan = t.p.path(tuple(range(n)),i,True)
                self.assertLessEqual(2*sum(op!="send" for op,peer,k in plan),t.INBOUND)
