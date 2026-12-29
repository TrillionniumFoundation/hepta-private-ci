"""Set E2_IMAGE to the native kernel to enable the ABI checks."""
from dataclasses import replace
import os
import unittest

from e2_shard import (D,W,Y,N,HEADER,MATRIX,WEIGHTS,WIDTH,Machine,
                      frame,pin,reference_local,reference_merge)


class Admission(unittest.TestCase):
    def setUp(self):
        self.raw = bytes(MATRIX.size)
        self.a,self.b = [pin(2801,0,i,2,self.raw) for i in (3,0)]
        self.args = (2801,0,[self.a,self.b])
        self.msg = [(self.a,self.raw),(self.b,self.raw)]

    def test_order_and_withdraw(self):
        payload = frame(*self.args,self.msg)
        self.assertEqual(payload,frame(*self.args,self.msg[::-1]))
        self.assertEqual(HEADER.pack(1)+self.raw,frame(2801,0,[self.b],self.msg[1:]))
        with self.assertRaises(ValueError):
            frame(2801,0,[self.b],self.msg)

    def test_invalid_delivery(self):
        for field,n in (("slot",1),("seed",2802),("cell",4),("version",1),("slot",False)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                frame(*self.args,[(replace(self.a,**{field:n}),self.raw),self.msg[1]])
        for msgs in (self.msg[:1],self.msg*2,self.msg[:1]*2,[],
                     [(self.a,self.raw[:-1]+b"x"),self.msg[1]],
                     [(self.a,self.raw[:-1]),self.msg[1]]):
            with self.assertRaises(ValueError):
                frame(*self.args,msgs)

    def test_wrong_snapshot(self):
        for record in ([],[self.a,self.a],[self.a,pin(2801,1,0,2,self.raw)]):
            with self.assertRaises(ValueError):
                frame(2801,0,record,self.msg)
        for field,n in (("slot",False),("version",0),("cell",8),("digest","x"*64)):
            t = replace(self.a,**{field:n})
            with self.assertRaises(ValueError):
                frame(2801,0,[t],[(t,self.raw)])


@unittest.skipUnless(os.environ.get("E2_IMAGE"),"compiled image required")
class ABI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kernel = Machine(os.environ["E2_IMAGE"])
        cls.raw = WIDTH.pack(.001,*([-.5]*12),1.,*([.25]*Y))*N
        cls.local = HEADER.pack(0)+cls.raw
        cls.result = reference_local(cls.raw)
        cls.merged = HEADER.pack(1)+cls.result

    def bad(self,data,rc,output=MATRIX.size,scratch=MATRIX.size):
        self.assertEqual((rc,None),self.kernel.invoke(data,output,scratch))

    def test_guard_and_bytes(self):
        self.assertEqual((0,self.result),self.kernel.invoke(self.local,MATRIX.size+31,
                                                          MATRIX.size+7,MATRIX.size))
        for i in range(1,9):
            packet = HEADER.pack(i)+self.result*i
            self.assertEqual((0,reference_merge([self.result]*i)),
                             self.kernel.invoke(packet,MATRIX.size,MATRIX.size,WEIGHTS.size))

    def test_bad_shape(self):
        for data,n in [(self.local,MATRIX.size),(self.merged,WEIGHTS.size)]:
            for raw in (b"",data[:7],data[:-1],data+b"x",HEADER.pack(2**64-1)+data[8:]):
                self.bad(raw,1)
            self.bad(data,1,n-1)
            self.bad(data,1,n,MATRIX.size-1)
        self.bad(HEADER.pack(9)+self.result*9,1)

    def test_late_invalid(self):
        for j,invalid in ((0,0.),(0,-.1),(0,1.5),(0,float("nan")),(D,.99),(1,8.01),
                          (D+1,128.01),(W,float("inf")),(W,float("-inf"))):
            row = list(WIDTH.unpack(self.raw[-WIDTH.size:]))
            row[j] = invalid
            self.bad(self.local[:-WIDTH.size]+WIDTH.pack(*row),2)

    def test_merge_damage(self):
        for i,v,rc in ((1,1.,2),(D,float("nan"),2),(D,-2.**33,2),
                       ((D-1)*(W+1),-.045,3),(0,-1.,3),(0,-.045+2**-26,3)):
            a = [0.]*(D*W)
            a[i] = v
            self.bad(HEADER.pack(1)+MATRIX.pack(*a),rc)
        a = [0.]*(D*W)
        a[1] = 1.
        b = [0.]*(D*W)
        b[W] = 1.
        self.bad(HEADER.pack(2)+MATRIX.pack(*a)+MATRIX.pack(*b),2)


if __name__=="__main__":
    unittest.main()
