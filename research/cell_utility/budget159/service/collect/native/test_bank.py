import json
import os
import unittest
from .bank import Bank
from .bench import reference,digest,LOC
from ..protocol import HERE,GROUPS,M


def execute(src,n,out,m):
    try:
        out.raw=reference(bytes(src))
    except ValueError:
        return 101
    return 0


def feed(bank,j,raw):
    a,b=os.pipe()
    try:
        os.write(b,raw)
    finally:
        os.close(b)
    try:
        bank.read(j,a)
    finally:
        os.close(a)


class Pipes(unittest.TestCase):
    def setUp(self):
        self.bank=Bank("normal",execute)
        self.row=json.loads((HERE/"history.json").read_bytes())["normal"]

    def stage(self,t,*,bank=None,wrong=None):
        b=bank or self.bank
        for j,frames in enumerate(self.row["frames"]):
            raw=bytearray.fromhex(frames[t])
            if j==0 and wrong is not None:
                raw[wrong]^=1
            feed(b,j,raw)
        return b.close_phase()

    def test_stale(self):
        b=self.bank
        old=self.stage(0)
        self.assertRaises(ValueError,b.remove,0)
        b.resume(old)
        self.assertRaises(ValueError,b.use,old)
        current=self.stage(1)
        self.assertEqual(b.use(current),4)
        self.assertRaises(ValueError,b.resume,current)
        after=b.remove(0)
        self.assertRaises(ValueError,b.use,current)
        self.assertEqual(b.use(after),self.row["arms"]["without_0"])
        for offset in (8,128):
            self.assertEqual(b.buffer[offset:offset+8],bytes(8))
        self.assertRaises(ValueError,b.remove,1)

    def test_wrong(self):
        self.assertRaises(ValueError,self.stage,0,wrong=4)
        other=Bank("normal",execute)
        token=self.stage(0,bank=other)
        self.assertRaises(ValueError,self.bank.use,token)
        other.resume(token)
        self.assertRaises(ValueError,self.stage,1,bank=other,wrong=5)
        self.assertRaises(ValueError,other.use,token)

    def test_truncated(self):
        for n in range(8):
            b=Bank("normal",execute)
            self.assertRaises(EOFError,feed,b,6,b"z"*n)
            self.assertEqual(b.buffer[56:64],bytes(8))
            self.assertRaises(ValueError,feed,b,6,bytes(8))
            self.assertRaises(ValueError,b.close_phase)

    def test_repeat_and_missing(self):
        raw=bytes.fromhex(self.row["frames"][0][0])
        feed(self.bank,0,raw)
        self.assertRaises(ValueError,feed,self.bank,0,raw)
        self.assertRaises(ValueError,self.bank.close_phase)
        self.assertRaises(ValueError,feed,self.bank,M,raw)

    def test_cross(self):
        one=self.stage(0)
        two=Bank("normal",execute)
        self.stage(0,bank=two)
        self.assertRaises(ValueError,two.resume,one)
        foreign=Bank("inverted",execute)
        self.assertRaises(ValueError,self.stage,0,bank=foreign)

    def test_agreement(self):
        x=json.loads((LOC/"active.json").read_bytes())
        h=json.loads((HERE/"history.json").read_bytes())
        self.assertEqual(x["history"],digest((HERE/"history.json").read_bytes()))
        self.assertEqual(x["hia"],json.loads((LOC/"parity.json").read_bytes())["build"]["hia"]["digest"])
        for name,stamp in x["source"].items():
            self.assertEqual(stamp,digest((LOC/name).read_bytes()))
        for g in GROUPS:
            self.assertEqual(x[g],dict(peers=M,stages=1+int(h[g]["advance"]),
                             decision=h[g]["arms"]["primary"],actions=h[g]["meter"]["attempts"],
                             tasks=h[g]["meter"]["arrivals"]))
        from statistics import median
        for k in ("c","d"):
            result=json.loads((LOC/("pipe-"+k+".json")).read_bytes())
            self.assertEqual((result["hia"],result["bank"]),(x["hia"],x["source"]["bank.py"]))
            for key,t in result["rows_ns"].items():
                self.assertEqual(len(t),576)
                diff=[b-a for a,b in zip(result["rows_ns"]["hia"],t)]
                self.assertEqual(result["paired"][key],[median(diff),sum(d>0 for d in diff),
                                                        median(t),sorted(t)[547]])
