from unittest import TestCase
from ..direct_flight_meter.codec import SUPPORT
from ..direct_flight_half.codec import prefix
from .codec import code,restore,frame,decode,LIMIT,MASS,RANGE,BASE

EDGES = {k:(0,1) for k in range(128)}
A = (0,0,2,60,0,1)
B = (383,1,19,86340,1349,1350)


class Trial(TestCase):
    def test_short(self):
        for k in range(384):
            side = k%2
            n = 4 if k%3==1 else 1
            for x,y in ((0,1),(0,LIMIT-1),(27,28),(LIMIT-2,LIMIT-1)):
                row = k,side,2+k%18,60*(1394+45*side),x*n,y*n
                raw = code(row,EDGES,True)
                self.assertEqual(len(raw),6)
                self.assertEqual(restore(EDGES,raw),row)
        self.assertEqual(int.from_bytes(code(A,EDGES,True),"big"),(BASE+1)*256**5)
        self.assertEqual(int.from_bytes(code(B,EDGES,True),"big"),(BASE+1)*256**5+MASS*RANGE-1)
        with self.assertRaises(ValueError):
            restore(EDGES,((BASE+1)*256**5+MASS*RANGE).to_bytes(6,"big"))

    def test_general(self):
        for r in ((0,0,3,1,0,1),(1,1,3,2701,65534,65535),
                  (1,0,3,60,1,4),(1,0,3,60,4,5),(0,0,3,60,0,1351)):
            v = code(r,EDGES,True)
            self.assertEqual(len(v),9)
            self.assertEqual(restore(EDGES,v),r)
        with self.assertRaises(ValueError):
            code((0,0,1,60,0,1),EDGES,True)

    def test_stream(self):
        for short in (False,True):
            for upload in (False,True):
                for h in ([A],[B],[]):
                    for n in (0,1,4,384):
                        f = {k:k%7 for k in range(n)}
                        raw,_ = frame(143,EDGES,short,upload,h,{},f,1)
                        self.assertEqual(decode(143,EDGES,short,upload,raw),(tuple(h),{},f,1))
                raw,_ = frame(1,EDGES,short,upload,[A],{}, {},1)
                for packet in (raw[:-1],raw+b" ",raw[:3],
                               raw[:-len(SUPPORT.encode(1,1))]+prefix([B])+SUPPORT.encode(1,1)):
                    with self.assertRaises(ValueError):
                        decode(1,EDGES,short,upload,packet)
                with self.assertRaises(ValueError):
                    decode(12,EDGES,short,upload,raw)
                with self.assertRaises(ValueError):
                    decode(2,EDGES,short,upload,raw)
            for h in ([A],[]):
                raw,n = frame(1,EDGES,short,True,h,{7:45},{2:6},0)
                self.assertEqual(n,7+8*len(h))
                self.assertEqual(decode(1,EDGES,short,True,raw),(tuple(h),{7:45},{2:6},0))
            raw,n = frame(1,EDGES,short,False,[B,A],{}, {},1)
            self.assertEqual(n,19)
            self.assertEqual(decode(1,EDGES,short,False,raw),((A,B),{}, {},1))
