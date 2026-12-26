from unittest import TestCase

import numpy as np

from .codec import (KINDS,compress,counts,decode_rows,expand,normalized,packet,
                    recover,row_code)
from .measure import measure,verify


def sample():
    x = np.zeros((6,320),"<f4")
    x[1,63] = 1
    x[1,319] = -1.
    x[2,64:128] = normalized(np.ones(64))
    x[3,64:67] = normalized(np.array([-2,3,59]))
    x[4,64:67] = normalized(np.array([3,-3,3]))
    x[5,64:67] = normalized(np.array([6,9,-15]))
    return x,np.array([0,0,1,1,0,1],"<f4")


class Codec(TestCase):
    def test_all(self):
        x,y = sample()
        copy,rec,clocks = measure(1,x,y)
        verify(x,y,copy)
        self.assertEqual(tuple(rec["lengths"]),KINDS)
        self.assertEqual(min(rec["lengths"].values()),rec["lengths"][rec["choice"]])
        self.assertGreaterEqual(clocks["encode"]["selection"],clocks["encode"]["bitmap_z"])
        high = np.zeros((512,320),"<f4")
        high[:,64:128] = x[2,64:128]
        yy = np.ones(len(high),"<f4")
        raw = row_code(high,yy)
        self.assertEqual(len(raw),89*512)
        verify(high,yy,decode_rows(raw,512))

    def test_integer_rays(self):
        rng = np.random.default_rng(114441)
        for i in range(1000):
            n = (i%64)+1
            a = rng.multinomial(64,np.full(n,1/n))
            a *= rng.choice((-1,1),n)
            v = normalized(a[a!=0])
            r = counts(v)
            self.assertLessEqual(sum(abs(r)),64)
            self.assertEqual(normalized(r).tobytes(),v.tobytes())

    def test_signed_zero_and_scope(self):
        for col in (0,63,64,319):
            x,y = sample()
            x[0,col] = -0.
            copy,rec,_ = measure(2,x,y)
            self.assertEqual(tuple(rec["lengths"]),KINDS[:2])
            verify(x,y,copy)
        for bad in (.6,np.nextafter(np.float32(0),np.float32(1))):
            x,y = sample()
            x[0,256] = bad
            self.assertIsNone(row_code(x,y))
        x[0,0] = .25
        with self.assertRaises(ValueError):
            measure(3,x,y)

    def test_tail_and_counts(self):
        x,y = sample()
        body = row_code(x[1:2],y[1:2])
        start = bytes(8)
        bad = [body[:-1],body+bytes(1),body[:-1]+bytes([128]),start+bytes([65]),
               start+bytes([1,0,2]),start+bytes([2,0,0,0]),
               start+bytes([2,1,0,0]),start+bytes([2,1,254,2,0])]
        for raw in bad:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    decode_rows(raw,1)
        good = packet("ray",1,1,body)
        for blob in (good[:-1],good+bytes(1),good[:20]+bytes(4)+good[24:]):
            with self.assertRaises(ValueError):
                recover(blob,"ray",1,1)

    def test_zlib(self):
        good = compress(bytes(1024))
        self.assertEqual(expand(good,1024),bytes(1024))
        for bad in (good[:-1],good+good,good+bytes(1),compress(bytes(1025)),bytes(24)):
            with self.assertRaises(ValueError):
                expand(bad,1024)
