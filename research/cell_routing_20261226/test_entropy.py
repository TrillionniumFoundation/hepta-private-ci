from array import array
import random
import unittest
import zlib

from entropy_codec import MAGIC,PLAIN,WIRE,decode,encode,rice,unrice,zigzag
from entropy_run import choose


class Frames(unittest.TestCase):
    def test_many_widths(self):
        r = random.Random(8438)
        for size in (1,2,17,117,1024,2081):
            for bits in range(16):
                limit = 1<<bits
                values = [r.randrange(-limit,limit) for _ in range(size)]
                body = array("h",values).tobytes()
                payload = b"s"*8+body
                frame = PLAIN.pack(MAGIC+16,12,25,len(payload))+payload
                data = encode(frame)
                self.assertEqual(decode(data,len(payload)),frame)
                self.assertLessEqual(len(data),len(frame)+1)
                raw = rice(zigzag(body))
                if raw:
                    self.assertEqual(unrice(raw[1],size,raw[0]-16),body)

    def test_endpoints(self):
        for kind,n in ((0,8324),(16,10),(272,12),(64,16648)):
            for x in (b"\x00",b"\xff",b"\x01\x80"):
                b = x*(n//len(x))
                raw = PLAIN.pack(MAGIC+kind,5,2,n)+b
                self.assertEqual(decode(encode(raw),n),raw)

    def test_damage(self):
        payload = zlib.compress(b"\x00"*8192)
        for raw in (WIRE.pack(MAGIC+64,5,1,len(payload),1)+payload,
                    WIRE.pack(MAGIC+64,5,1,8,19)+b"\0"*8,
                    WIRE.pack(MAGIC+16,3,4,9,16)+b"1"*8+b"\0",
                    WIRE.pack(MAGIC+16,3,4,9,16)+b"1"*8+b"\xff"):
            with self.assertRaises(ValueError):
                decode(raw,128)
        with self.assertRaises(ValueError):
            unrice(b"\x01\0",1,0)

    def test_online_reserve(self):
        charges = [2,4,3,5]
        self.assertEqual(choose(charges,1,5,4,14),dict(online=2,offline=3,limit=14))
        for budget in range(5,50):
            d = choose(charges,1,5,4,budget)
            self.assertLessEqual(d["online"],d["offline"])
            self.assertLessEqual(5+sum(charges[:d["online"]]),budget)
            if d["online"]<4:
                self.assertGreater(10+sum(charges[:d["online"]]),budget)
