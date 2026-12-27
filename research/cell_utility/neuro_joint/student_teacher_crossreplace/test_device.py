import unittest
from io import BytesIO

from . import device as d,train as t


class Device(unittest.TestCase):
    def test_messages(self):
        labels = d.LESSON.pack(3,1)*8
        row = d.counts(labels)
        coarse,detail = d.unpack(row,8)
        self.assertEqual(coarse[1],8)
        self.assertEqual(detail,{3:[0,8,0]})
        bad = [row[:-1],row+b"\x00",row[:1]+bytes(1)+row[2:],row[:91]+d.HISTORY.pack(82,0,8,0)]
        for malformed in bad:
            with self.assertRaises(ValueError):
                d.unpack(malformed,8)
        with self.assertRaises(ValueError):
            d.counts(d.LESSON.pack(30*48,2)*8)
        with self.assertRaises(ValueError):
            d.counts(d.LESSON.pack(30,3)*8)
        out = d.unpack(t.merge([row]*3),24)
        self.assertEqual(out[1],{3:[0,24,0]})

    def test_process(self):
        payload = d.LESSON.pack(3,1)*8*d.N
        header = d.SPAN.pack(len(payload))+payload
        out = BytesIO()
        d.serve(BytesIO(header+b"\x00\xff"),out)
        self.assertEqual(len(out.getvalue()),1+1+96+d.TIMES.size)
        for b in (header,header+b"\x2a",header[:-1]):
            with self.assertRaises(ValueError):
                d.serve(BytesIO(b),BytesIO())

    def test_keys(self):
        self.assertEqual(t.keys(2,3,"012"),(6,7,2))
        self.assertEqual(len(set(t.ORDERS)),936)
        for m in range(8):
            self.assertEqual(t.level("airline",m)+t.level("retail",m),3)
