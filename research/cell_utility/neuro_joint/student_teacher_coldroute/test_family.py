from itertools import product
from struct import pack
from unittest import TestCase

from . import bridge
from .family import mask,receiver
from .family_score import flags,reconstruct
from .routes import SIZES


class Families(TestCase):
    def test_all_counts(self):
        for shares in SIZES:
            for positive in product(*(range(n+1) for n in shares)):
                body=b""
                offers=[]
                for lane,(n,p) in enumerate(zip(shares,positive)):
                    items=b"".join(pack("<HBH",lane*16384+i,int(i<p),i) for i in range(n))
                    body+=items
                    offers.append({n:items})
                received=mask(bytes([sum(shares)])+body)
                self.assertEqual(received,flags(offers,shares))
                self.assertEqual(received&1,1)
                self.assertEqual(bool(received&32),tuple(shares)==positive)
                self.assertTrue(not received&16 or received&2)
                self.assertTrue(not received&8 or received&2)
                self.assertTrue(not received&2 or received&4)
        self.assertRaises(ArithmeticError,mask,b"\0")

    def test_piped(self):
        groups=[[(j%3,t,k*3+t,int((k+j+t)%5 in (0,1))) for t in range(3) for j in range(n)]
                for k,n in enumerate([10,16,20,11,33])]
        stream=bridge.prepare(groups)
        with receiver() as child,bridge.receiver() as old:
            for kind,arm in (("mms","candidate"),("mobile12","left"),
                             ("mobile12","right"),("service","basic_3")):
                original,plain,prior,_=bridge.operate(old,stream,kind,arm)
                code,multi,now,wire=bridge.operate(child,stream,kind,arm)
                self.assertEqual((original,prior),(code,now))
                self.assertEqual(plain,bytes(k&1 for k in multi))
                row=reconstruct(stream,code,2)
                start=0
                for _ in stream:
                    n,policy,digest,buffer=next(row)
                    data=bytes(x*policy for x in plain[start:start+n])
                    digest.update(data)
                    buffer.extend(data)
                    start+=n
                seal,reply=next(row)
                self.assertEqual(reply,multi)
                self.assertEqual(wire,seal.hex())
