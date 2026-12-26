from fractions import Fraction as Q
from unittest import TestCase

from . import train as f,evaluate as e,audit

np=f.np


class Confirm(TestCase):
    def test_index(self):
        number=17
        keys={f.point(number,j) for j in range(f.N)}
        self.assertEqual(len(keys),6144)
        self.assertTrue(all(n>=3<<256 and j<3072 for n,j in keys))
        self.assertRaises(ArithmeticError,f.point,number,f.N)
        self.assertRaises(ArithmeticError,f.point,-1,0)

    def test_audit(self):
        gains=np.ones((4,48),dtype=np.int64)
        gains[1,3]=-1
        changes=np.zeros_like(gains)
        changes[0,2]=923
        changes[1,3]=-497
        result,rows=e.moments(gains,changes,Q(1),Q(1,960))
        raw=dict(primary=result,unit=e.UNIT,counts=rows,comparisons=dict(local=dict(delta=result["average_x"])),
                 methods=dict(four=dict(within=result["average_x"]),local=dict(within="0")))
        constants=dict(B="1",M="1/960")
        self.assertEqual(audit.proof(raw,constants)["panels"],4)
        result["lower"]="1/2000"
        self.assertRaises(ValueError,audit.proof,raw,constants)

    def test_fees(self):
        clock=dict(communication=dict(transport=dict(cpu=10,children=23),encode=dict(cpu=1)),
                   phases={k:dict(cpu=200) for k in ["local","four","legacy_local_choice","legacy_peer_choice",
                                                     "legacy_peer_posterior"]},receiver=dict(all=dict(cpu=10**9)))
        base={k:dict(bytes=941,verify_and_open=dict(cpu=10**9)) for k in ("PKS1_zlib","PKM1_zlib")}
        base["receiver_decode"]=dict(cpu=15)
        bill=f.t.tree.ledger(f.N,4,16)
        prices=e.pricing(Q(1,100),Q(1,10),clock,bill,dict(transfers=base),base)
        self.assertEqual(Q(prices["infinite"]["wire"]),Q(145,48))
        self.assertEqual(Q(prices["PKS1_zlib"]["windows"][100]["wire"]),Q(145,48)+Q(941,100))
        self.assertEqual(Q(prices["PKS1_zlib"]["cpu"]),2)
