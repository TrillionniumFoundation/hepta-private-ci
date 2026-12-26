from unittest import TestCase

from . import measure as m

p = m.p


class Wire(TestCase):
    def test_groups(self):
        sheet = dict(members=bytes([0,1,2]*16).hex())
        self.assertEqual(m.groups(sheet)[1],tuple(range(1,48,3)))
        self.assertRaises(ArithmeticError,m.groups,dict(members=bytes([0,1,2]*15+[0,1,0]).hex()))

    def test_totals(self):
        codec = p.basis.Codec.make([(1,2,3),(90,80,70),(100,90,80)])
        for k in range(1,17):
            group = tuple(range(k))
            for protocol in (p.TREE,p.RAW,p.PACKED,p.DROP) if k==16 else (p.TREE,):
                wire = m.expected(codec,protocol,group)
                expected = 0
                for i in group:
                    for step,(op,j,count) in enumerate(p.path(group,i,protocol==p.TREE)):
                        if op not in ("both","send") or (protocol==p.DROP and i==0 and step==3):
                            continue
                        expected += p.n.ROW.size if protocol==p.RAW else codec.bytes(128*count)["basis"]
                self.assertEqual(wire["payload"],expected)
                self.assertEqual(wire["data"],wire["flags"])
                self.assertEqual(wire["calls"],k-1 if protocol==p.TREE else 64-int(protocol==p.DROP))
