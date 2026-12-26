from unittest import TestCase
from . import price as p


class Header(TestCase):
    def test_versions(self):
        for step,(version,n) in p.VERSIONS.items():
            body=bytes(142)
            wire=p.encode(step,n,64,5,[-91,0],body)
            self.assertEqual((len(wire),wire[24:]),(166,body))
            self.assertEqual(p.struct.unpack("<BBHIqq",wire[:24]),(version,5,n,64,-91,0))
