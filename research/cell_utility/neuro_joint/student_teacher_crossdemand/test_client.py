import unittest
from collections import Counter
from .client import build, find, send, payload, create, query, receive, Client, LEVELS


class Test(unittest.TestCase):
    def test_index(self):
        for level,old,new,missing in (("H",258,3,12),("R",b"abcdef",b"ab",b"abc")):
            b,cost=build(level,[(old,100),(new,30),(old,101)])
            self.assertEqual(cost["bytes"],12 if level=="H" else 28)
            self.assertEqual(cost["scan"],12 if level=="H" else 26)
            self.assertEqual(find(level,b,payload(level,old)),101)
            self.assertEqual(find(level,b,payload(level,new)),30)
            self.assertIsNone(find(level,b,payload(level,missing)))

    def test_limits(self):
        ids=[[t*16384+i for i in range(24)] for t in range(3)]
        source={serial:((i,b"\0"+bytes([i])),int(i==0)) for lane in ids for i,serial in enumerate(lane)}
        timing=Counter()
        ok,group,tables,counts=create(source,ids,timing)
        self.assertTrue(ok)
        unit=group["H",7]
        self.assertEqual(unit.step(0,source,tables["H"],timing),[(3,1),(0,0)])
        unit.step(1,source,tables["H"],timing)
        self.assertEqual(unit.step(1,source,tables["H"],timing),[(0,1),(0,1)])
        for key in (30,30,*range(2,18)):
            unit.step(key,source,tables["H"],timing)
        stats=unit.settle()
        self.assertEqual((stats["labels"],stats["empty"],stats["requests"]),(24,3,81))
        self.assertEqual(stats["demand"],75)
        self.assertEqual(stats["matched"],147)

    def test_cold(self):
        ok,g,b,_=create({},[[],[],[]],Counter())
        self.assertFalse(ok)
        self.assertEqual(query((3,b"abcdef"),g,{},b,Counter()),[bytes(6)]*2)

    def test_do_not_use_unselected_labels(self):
        class Sealed(dict):
            def __getitem__(self,key):
                if key not in (23,0):
                    raise AssertionError("label requested before selection")
                return super().__getitem__(key)
        b,_=build("R",((b"a",serial) for serial in range(24)))
        store=Sealed({0:((1,b"a"),0),23:((9,b"a"),1)})
        yes,passive=send(store,b,b"\1"+payload("R",b"a"),0)
        self.assertEqual(receive("R","matched",passive,b"a"),(0,b"a",0))
        self.assertEqual(receive("R","demand",yes,b"a"),(23,b"a",1))
        self.assertEqual(send({},b,b"\1"+payload("R",b"b"),0),(b"\0",b"\0"))
