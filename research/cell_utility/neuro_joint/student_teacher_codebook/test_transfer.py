from hashlib import sha256
from unittest import TestCase
import zlib

from . import child as c,transfer as t


class Frames(TestCase):
    def test_local(self):
        body=b"PXL1"+bytes([1,2,6,0])
        test=lambda data:c.decode("PXL1",data,False,sha256(data).hexdigest())
        self.assertEqual(test(body),body)
        self.assertEqual(t.frame(body),(body,False))
        for invalid in (body+b"0",body[1:],b"!"+body[1:]):
            self.assertRaises(ArithmeticError,test,invalid)
        self.assertRaises(ArithmeticError,c.decode,"PXL1",body,False,"00"*32)

    def test_compressed(self):
        data=b"PXA1"+bytes([1,2,6,0])+bytes(7488)
        decode=lambda buf:c.decode("PXA1",buf,True,sha256(buf).hexdigest())
        frame,packed=t.frame(data)
        self.assertTrue(packed)
        self.assertEqual(decode(frame),data)
        for invalid in (frame[1:],frame[:-1],frame+b"!",zlib.compress(data+b"0")):
            self.assertRaises((ArithmeticError,zlib.error),decode,invalid)
