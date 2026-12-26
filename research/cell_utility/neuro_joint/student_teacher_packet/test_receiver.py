from unittest import TestCase
from tempfile import TemporaryDirectory
import zlib

from . import isolate as a,receiver

np=a.a.np


class Receiver(TestCase):
    def test_abi(self):
        with a.a.l.compiled() as (_,info),TemporaryDirectory() as folder:
            original=a.artifact_in(folder,info)
            self.assertEqual(a.x.digest(original.read_bytes()),info["binary"])

    def test_independent_decode(self):
        data=np.random.default_rng(49).random((48,96)).astype(a.a.l.F)
        data[:,0]=1
        data[-1,-1]=np.ldexp(a.a.l.F(1),-2500)
        body=a.a.encode(data)
        self.assertTrue(np.array_equal(receiver.load(body,48*96),data))
        self.assertEqual(receiver.encode(data),body)
        frame=zlib.compress(a.a.wire.header(a.a.wire.PARAM)+bytes(1728)+body)
        self.assertEqual(receiver.open_frame(frame,"PKS1",a.x.digest(frame))[1728:],body)
        self.assertRaises(ArithmeticError,receiver.open_frame,frame,"PKM1",a.x.digest(frame))
