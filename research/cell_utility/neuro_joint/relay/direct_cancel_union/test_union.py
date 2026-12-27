from itertools import combinations
from math import comb
from unittest import TestCase
from .run import lower_bits
from .codec import FORMATS,FRAME,encode,decode,star,summarize


class Test(TestCase):
    def test_set_bound(self):
        for n in range(1,9):
            for k in range(n+1):
                vectors = {tuple(len(set(s)|{x}) for x in range(n)) for s in combinations(range(n),k)}
                self.assertEqual(len(vectors),comb(n,k))
                bits = lower_bits(n,k)
                self.assertLessEqual(len(vectors),2**bits)
                if bits:
                    self.assertLess(2**(bits-1),len(vectors))

    def test_frames(self):
        keys = {("AB","2024-05-01"):0,("AB","2024-06-01"):2,("航","2024-12-12"):1}
        for fmt in FORMATS[1:]:
            for items in (keys,{},dict(reversed(list(keys.items())))):
                message = encode(items,fmt,17)
                self.assertEqual(decode(message,fmt,17),items)
                with self.assertRaises(ValueError):
                    decode(message,fmt,16)
                with self.assertRaises(ValueError):
                    decode(message+b"a",fmt,17)
        raw = encode(keys,"zdictionary",72)
        seq,kind,size = FRAME.unpack_from(raw)
        with self.assertRaises(ValueError):
            decode(FRAME.pack(seq,kind,size+1)+raw[FRAME.size:]+b"x","zdictionary",72)

    def test_dedup(self):
        a,b = ("A","2024-05-01"),("B","2024-05-01")
        same = [{a:0},{a:0}]+[{}]*6
        other = [{a:0},{b:0}]+[{}]*6
        self.assertEqual(star(same,0,"counts")[0],star(other,0,"counts")[0])
        for fmt in FORMATS[1:]:
            for i in range(8):
                answer,cost,_ = star(same,i,fmt)
                self.assertEqual(answer,summarize({a:0}))
                self.assertNotEqual(answer,star(other,i,fmt)[0])
                self.assertEqual(sum(cost["incident"]),2*cost["bytes"])
            with self.assertRaises(ValueError):
                star([{a:0},{a:1}]+[{}]*6,0,fmt)
        self.assertEqual(star(other,0,"counts")[1]["bytes"],644)
