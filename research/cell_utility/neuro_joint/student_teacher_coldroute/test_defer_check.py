from unittest import TestCase
from .defer_check import code,identify
from .routes import SIZES


class Packet(TestCase):
    def test_index(self):
        n=12*next(i for i,x in enumerate(SIZES) if tuple(x)==(4,4,4))
        tag=(1,(4,4,4),39,1,(39,44),(39,44,3),7,11)
        data=code("mms",{"heads":[n,n]},"Z+past",{identify(tag,"Z+past")})
        self.assertEqual(data[8:],bytes([0,0,1,0,124,2,0,39,0,44,0]))
        original=code("mms",{"heads":[n,n]},"Z",{identify(tag,"Z")})
        self.assertEqual(original[8:],bytes(31)+b"\x10")
        self.assertEqual(identify(tag,"Z+at"),(1,(4,4,4),44))
