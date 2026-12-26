from itertools import combinations
from io import BytesIO
from math import comb
from unittest import TestCase

from ..direct_flight_meter.codec import SUPPORT
from .codec import indices,CODES,CAP,budget
from .service import transform,run,legacy


class Trial(TestCase):
    def test_capacity(self):
        for c in CODES.values():
            self.assertLessEqual(budget(c.width,c.count,c.wide),CAP)
            self.assertGreater(budget(c.width,c.count+1,c.wide),CAP)
            self.assertTrue(c.tree)
        for m in range(1,9):
            for row in combinations(range(12),m):
                r = sum(comb(k,i+1) for i,k in enumerate(row))
                self.assertEqual(indices(m,r),list(row))

    def test_fallback(self):
        c = CODES["escape"]
        for k in (0,1):
            j = 0
            for v in range(65536):
                if c.short(k,v) is None:
                    self.assertEqual(c.nonshort(k,v),j)
                    self.assertEqual(c.restore(k,j),v)
                    j += 1
            self.assertEqual(j,65536-c.count)
        for i in range(8):
            wide = {j:0 for j in range(8)}
            wide[i] = 65535
            self.assertEqual(c.transmit(143,wide),(wide,32))
        self.assertEqual(c.transmit(13,{1:3}),({1:3},4))
        self.assertEqual(CODES["short"].project(1,3),None)
        self.assertEqual(CODES["short"].project(1,3601*4),3601*4)
        self.assertEqual(CODES["short"].project(1,3602*4),None)

    def test_prefix(self):
        for c in CODES.values():
            for (m,w),(n,lo,end,size) in c.tree.items():
                for offset in (0,1,size-1,size,end-lo-1):
                    entry = c.restore_entry(m,w,offset)
                    self.assertEqual(c.prefix(entry),(lo+offset).to_bytes(n,"big"))
                    self.assertEqual(c.transmit(1,entry),(entry,n))
                    self.assertEqual(c.transmit(143,entry),(entry,n))
            self.assertEqual(c.transmit(1,{}),({},0))
            record = {0:c.project(0,1),383:c.project(383,1)}
            first = c.prefix(record)+SUPPORT.encode(11,0)
            second = SUPPORT.encode(13,(1<<384)-1)
            combined = BytesIO(first+second)
            self.assertEqual(c.receive(11,combined.read),(record,0))
            self.assertEqual(c.receive(13,combined.read),({},(1<<384)-1))
            for seq,raw in ((11,first[:-1]),(11,b"\\xff"*32),(11,b"\\xfe"*32),(12,first),(10,first)):
                with self.assertRaises(ValueError):
                    c.receive(seq,BytesIO(raw).read)

    def test_rounded(self):
        c = CODES["upper50"]
        self.assertEqual([c.project(1,v) for v in (0,1,199,200,201,2800,2801)],
                         [200,200,200,200,400,2800,None])
        rows = {t:[{} for i in range(8)] for t in range(1,12)}
        rows[1][3] = {1:196,0:5000}
        rows[2][3] = {1:4}
        rounded,info = transform(rows,c)
        self.assertEqual(info,[3,0,1,2,1])
        self.assertEqual(rounded[1][3],{1:200})
        self.assertFalse(rounded[2][3])

    def test_meter(self):
        rows = {t:[{3*i:400-t} for i in range(8)] for t in range(1,12)}
        original,charges = legacy(rows,False)
        fresh,fees = run(rows,CODES["escape"],True)
        self.assertEqual(fresh,original)
        self.assertEqual(charges[2],fees[2])
        self.assertLess(fees[0]+fees[1],charges[0]+charges[1])
        for c in CODES.values():
            inputs,_ = transform(rows,c)
            actual,usage = run(inputs,c,False)
            self.assertEqual((actual,usage),run(inputs,c,True))
            self.assertLessEqual(usage[2],336)
            self.assertEqual(usage[2],usage[0]+usage[1]+usage[3])
