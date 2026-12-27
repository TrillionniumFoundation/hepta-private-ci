from itertools import product
from unittest import TestCase

from . import device as d


class Device(TestCase):
    def test_offer(self):
        for i,order in enumerate(d.ORDERS):
            for tokens in product(d.WORDS,repeat=4):
                index,n = d.choose(bytes([i]),tokens)
                self.assertEqual(index,min(range(4),key=lambda j:order.index(tokens[j])))
                self.assertEqual(n,tokens.index(order[0])+1 if order[0] in tokens else 4)
        for raw in (b"",b"00",b"\x18"):
            with self.assertRaises(ValueError):
                d.choose(raw,(0,2,1,3))

    def test_fields(self):
        for b in (4,5):
            for n in range(1,33):
                values = [i%(1<<b) for i in range(n)]
                raw = d.encode_fields(values,b)
                self.assertEqual(d.read_fields(raw,n,b),values)
                if b*n%8:
                    with self.assertRaises(ValueError):
                        d.read_fields(raw[:-1]+bytes([raw[-1]|1]),n,b)

    def test_conflict(self):
        p = d.packet
        old = (13,13,0,0)
        with self.assertRaises(ValueError):
            d.advance(old,p.message(2,13))
        initial = d.current_prior(p.encode(old,12,False))
        self.assertEqual(initial,(1,0,0,0,0,1))
        self.assertEqual([d.decide(initial,i) for i in range(4)],[19]*4)
        current = d.update(initial,p.message(2,13))
        self.assertEqual([d.decide(current,i) for i in range(4)],[0,0,38,38])
        with self.assertRaises(ValueError):
            d.update(current,p.message(0,13))
