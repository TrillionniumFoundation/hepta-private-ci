from hashlib import sha256
from unittest import TestCase
import zlib

from . import packet as a

np,wire=a.np,a.wire


class Input(TestCase):
    def test_exact(self):
        values=np.array([[a.l.SIZE,0,0,0]]+[[a.l.SIZE-3,1,1,1]]*95,dtype=np.uint64)
        corr=np.asarray(np.random.default_rng(27).random((48,96)),dtype=a.l.F)
        corr[:,0]=1
        corr[3,1]=np.nextafter(a.l.F(1),a.l.F(0))
        corr[4,2]=np.ldexp(a.l.F(1),-2700)
        body=a.compact(values,corr)
        self.assertEqual(len(body),47816)
        weights,table=a.unpack(body)
        self.assertTrue(np.array_equal(values,weights) and np.array_equal(table,corr))
        for changed in (body[1:],b"!"+body[1:],body+b"*",body[:8]+b"\xff"*18+body[26:],
                        body[:1736]+bytes(8)+body[1744:],body[:-2]+b"\xff\x7f"):
            self.assertRaises(ArithmeticError,a.unpack,changed)
        data=zlib.compress(body)
        for invalid in (data[1:],data[:-1],data+b"x",zlib.compress(body+b"x")):
            self.assertRaises((ArithmeticError,zlib.error),wire.read,invalid,wire.PARAM,True,sha256(invalid).digest())
        self.assertRaises(ArithmeticError,wire.read,data,wire.PARAM,True,bytes(32))
        self.assertEqual(wire.read(data,wire.PARAM,True,sha256(data).digest()),body)

    def test_limits(self):
        weights,table,_,_=a.source()
        body=a.compact(weights,table)
        self.assertTrue(np.array_equal(a.unpack(body)[1],table))
        for use_compression in (True,False):
            delivery,_=a.transport(body,wire.PARAM,use_compression)
            self.assertEqual(delivery["receipt"],32)
