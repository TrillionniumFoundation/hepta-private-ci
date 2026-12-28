from functools import lru_cache
from hashlib import sha256
import io
from itertools import combinations,product
import unittest
import numpy as np

from .wire import HEADER,pack,decode,receive,send,get,put,VERSION
from .cache import simulation


def optimum(seq,cap):
    @lru_cache(None)
    def best(i,resident):
        if i==len(seq):
            return 0
        need = frozenset(seq[i])
        rest = resident-need
        return len(need-resident)+min(best(i+1,need.union(chosen))
                       for chosen in combinations(rest,min(cap-len(need),len(rest))))
    return best(0,frozenset())


class Frames(unittest.TestCase):
    def test_array(self):
        m = np.array([0,1,256,257*512**5+257*512**4+19],dtype=np.int64)
        counts = np.array([2,1,100000,49],dtype=np.int64)
        for codec in (0,1,2):
            raw = pack(3,(m,counts),codec)
            r = io.BytesIO()
            self.assertEqual(send(r,raw),len(raw)+4)
            r.seek(0)
            self.assertEqual(receive(r),raw)
            expected = sha256(raw).digest()
            a,b = decode(raw,3,codec,expected)
            np.testing.assert_array_equal(a,m)
            np.testing.assert_array_equal(b,counts)
            for pos in range(len(raw)):
                changed = bytearray(raw)
                changed[pos] ^= 1
                with self.assertRaises(ValueError):
                    decode(bytes(changed),3,codec,expected)
            with self.assertRaises(ValueError):
                decode(raw,2,codec,expected)
            with self.assertRaises(ValueError):
                receive(io.BytesIO(r.getvalue()[:-1]))
            v = list(HEADER.unpack_from(raw))
            v[1] = VERSION+1
            stale = HEADER.pack(*v)+raw[HEADER.size:]
            with self.assertRaises(ValueError):
                decode(stale,3,codec,sha256(stale).digest())

    def test_table_and_integer(self):
        for k in (0,128,2**54-1):
            buf = bytearray()
            put(buf,k)
            self.assertEqual(get(buf,0),(k,len(buf)))
        for val in (b"\x80",b"\x80\x00",b"\xff"*8):
            with self.assertRaises(ValueError):
                get(val,0)
        for pairs in (b"\x01\x01\x00\x01",b"\x01\x02\x01\x00",
                      b"\x01\x01\x01\x02",b"\x01\x01\x01\x01\x01"):
            bad = HEADER.pack(b"BC01",VERSION,2,1,2,2,len(pairs))+pairs
            with self.assertRaises(ValueError):
                decode(bad,2,1,sha256(bad).digest())
        for k in (257,256*512,258*512,257*512,514*512+257*512):
            with self.assertRaises(ValueError):
                pack(1,(np.array([k]),np.array([1])),0)

    def test_pairs(self):
        for seq in product(tuple(combinations(range(4),2)),repeat=4):
            for cap in (2,3,4):
                request = simulation(seq,[1]*8,cap,True)
                self.assertEqual(request["misses"],optimum(seq,cap))
                self.assertLessEqual(request["misses"],simulation(seq,[1]*8,cap,False)["misses"])
