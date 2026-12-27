from contextlib import ExitStack
from io import BytesIO
import unittest

from . import transfer as t

d = t.d


def packet(success=True,length=1):
    # Leading dialogue empties, then an identity request and its completed return.
    prefix = bytes(length)+bytes((2,1,32))
    context = t.SimpleNamespace(history=44,roles=prefix)
    keys = t.fit.fit.old.identifiers(context)
    return t.fit.encode([(keys,2 if success else 0)]*8)


class Recovery(unittest.TestCase):
    def test_sequence(self):
        worker = d.Device()
        worker.apply(1,d.LOAD,packet())
        worker.apply(2,d.JOIN)
        with self.assertRaises(ValueError):
            worker.apply(2,d.JOIN)
        with self.assertRaises(ValueError):
            worker.apply(3,d.JOIN)
        with self.assertRaises(ValueError):
            worker.apply(3,d.CLEAR)
        self.assertEqual(worker.serial,2)
        worker.apply(3,d.DROP)
        worker.apply(4,d.CLEAR)
        self.assertIsNone(worker.pending)
        with self.assertRaises(ValueError):
            worker.apply(6,d.QUIT)

    def test_veto(self):
        book = t.Ledger()
        for i in (0,1):
            book.join(i,d.slim(packet(i==0)))
        self.assertEqual(book.live[0,44],(1,2))
        book.drop(1)
        self.assertEqual(book.live[0,44],(1,0))
        book.drop(0)
        self.assertFalse(book.live)

    def test_codes(self):
        for n in (1,252,253,300):
            msg = packet(length=n)
            thin = d.slim(msg)
            self.assertEqual(len(thin)+23,len(msg))
            self.assertEqual(len(t.decode(thin)),8)
            with self.assertRaises((ValueError,ArithmeticError)):
                t.decode(thin[:-1])
            with self.assertRaises(ValueError):
                d.slim(msg[:-1])
            with self.assertRaises(ValueError):
                d.slim(bytes([255])+msg[1:])
        with self.assertRaises(ValueError):
            d.context(bytes([2,2,32,32]))
        with self.assertRaises(EOFError):
            d.receive(BytesIO(b"123"))

    def test_pipes(self):
        controller = t.Channel()
        with ExitStack() as stack:
            controller.connect(stack)
            t.assembly(controller,[packet(),packet(False),packet(length=256)])
            controller.shutdown()
        self.assertEqual(controller.meter["join"]["calls"],18)
        self.assertEqual(controller.meter["drop"]["calls"],18)
