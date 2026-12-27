from unittest import TestCase
from .defer import online,aliases,TABLES
from .defer_pack import write,read,enabled
from .routes import SIZES


class Prefix(TestCase):
    def test_causality(self):
        a=online(b"\x03\x00\x06\x00\x99\x01",b"\x00\x01\x00")
        b=online(b"\x03\x00\x06\x00",b"\x00\x01")
        self.assertEqual(a,b)
        self.assertEqual(a,(3,6))
        self.assertIsNone(online(b"\x02\x00",b"\x00"))
        x=aliases(2,(3,6,43),1,0,4)
        y=aliases(2,(3,6),1,1,7)
        self.assertEqual(x[:4],y[:4])
        self.assertNotEqual(x[4],y[4])

    def test_packet(self):
        code=12*next(i for i,x in enumerate(SIZES) if tuple(x)==(4,4,4))
        for k,entry in zip(TABLES,aliases(124,(11,123,90),1,2,3)[:4],strict=True):
            data=[{entry},set()]
            raw=write("mms",[code,code],k,data)
            table=read("mms",[code,code],k,raw)
            self.assertEqual(table,data)
            self.assertTrue(enabled(124,(11,123),k,table[0]))
            self.assertFalse(enabled(124,None,k,table[0]))
            self.assertFalse(enabled(123,(11,123),k,table[0]))
            self.assertFalse(enabled(124,(11,123),k,table[1]))
            self.assertEqual(len(raw),{"Z":40,"Z+past":19}.get(k,15))

            self.assertRaises(ArithmeticError,read,"mms",[code,code],k,raw+b"\x00")
            self.assertEqual(write("mms",[code,code],k,[set(),set()]),b"")
