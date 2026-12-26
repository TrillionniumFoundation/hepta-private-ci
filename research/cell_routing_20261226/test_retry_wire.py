from io import BytesIO
from struct import pack
from types import SimpleNamespace
import unittest

from entropy_codec import MAGIC,P,PLAIN,encode
from retry_wire import Denied,Endpoint,Last,Ledger,replay_initial


class Retry(unittest.TestCase):
    def test_last_and_refusal(self):
        slot = Last(1)
        for bad in (1,-1,50):
            with self.assertRaises(ValueError):
                slot.apply(bad,b"a",lambda:b"b")
        self.assertEqual(slot.apply(0,b"q",lambda:b"z"),b"z")
        self.assertEqual(slot.apply(0,b"q",lambda:None),b"z")
        with self.assertRaises(ValueError):
            slot.apply(0,b"other",lambda:b"corruption")
        with self.assertRaises(ValueError):
            slot.apply(1,b"a",lambda:b"")
        self.assertEqual(slot.apply(1,b"a",lambda:b"next"),b"next")
        with self.assertRaises(ValueError):
            slot.apply(0,b"q",lambda:b"z")
        self.assertEqual((slot.step,slot.hits,slot.reply),(1,1,b"next"))

    def test_budget(self):
        for early in range(14):
            for late in range(5):
                log = Ledger(0,0)
                log.remaining = [(0,1,"q")]*early+[(0,36,"r")]*late
                ok = True
                try:
                    for event in log.remaining.copy():
                        self.assertTrue(log.consume(*event))
                except Denied:
                    ok = False
                self.assertEqual(ok,early+4*late<=11)
                self.assertLessEqual(log.used,96089)

    def simulate(self,lost):
        h = PLAIN.pack(MAGIC,0,0,4*P)
        initial = h+pack("<H",1)+bytes(4*P-2)
        q = PLAIN.pack(MAGIC+16,0,1,10)+pack("<dh",0.5,7)
        reply = PLAIN.pack(MAGIC+16,0,1,10)+pack("<dh",1.0,2)
        child = SimpleNamespace(stdin=BytesIO(),stdout=BytesIO(initial+reply))
        log = Ledger(0,0)
        log.remaining = [(0,0,"r")]+[(0,1,x) for x in lost]
        link = Endpoint(0,child,log)
        try:
            self.assertEqual(link.read(PLAIN.size)+link.read(4*P),initial)
            link.write(q)
            link.flush()
            self.assertEqual(link.read(PLAIN.size)+link.read(10),reply)
            self.assertEqual(child.stdin.getvalue(),q)
            self.assertEqual((log.committed,link.last.hits),(2,1+lost.count("r")))
            a,b,c = map(lambda t:len(encode(t)),(initial,q,reply))
            self.assertEqual(log.extra,a+len(replay_initial(0))+len(lost)*b+lost.count("r")*c)
            self.assertEqual(log.sent+log.received-log.extra,a+b+c)
            self.assertEqual(log.retry-log.extra,int(lost.startswith("q"))*c)
        finally:
            link.close()

    def test_both_sides(self):
        for path in ("","q","r","qq","qr","rq","rr","qrr","rqr","qqqqqrq"):
            with self.subTest(path=path):
                self.simulate(path)
