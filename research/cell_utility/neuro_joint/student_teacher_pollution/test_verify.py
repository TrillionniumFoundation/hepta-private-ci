from hashlib import sha256
from unittest import TestCase

from . import verify as v,solve as s


class Direct(TestCase):
    def test_bits(self):
        x=bytes([1,0,1,0,1,0,0,1,0])
        record=dict(packed=s.pack(x),length=len(x),ones=sum(x),digest=sha256(x).hexdigest())
        self.assertEqual(v.digits(record,3,3),x)

    def test_columns(self):
        width=9
        positions=[15,14,13,12,11,10,9,8,7]
        row=[0]*(4*v.K+1)
        for jump in (-800,-6,-2,0,1,2,5,200):
            row[2*v.K+jump]=v.S//8
        for lifetime in (True,False):
            cols=v.columns(row,width,lifetime)
            for x,col in enumerate(cols):
                def expected(move):
                    y=x+(-move if lifetime else move)
                    if 0<=y<width:
                        return positions[y]
                    return 15 if (y<0 if lifetime else y>=width) else 0
                direct=sum(expected(j) for j in (-800,-6,-2,0,1,2,5,200))//8
                self.assertEqual(v.value(col,positions,15),direct)
