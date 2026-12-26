import unittest
from .protocol import (Node,Round,OBS,WAIT,PREFIX,M,B,tag,FULL_CUT,FULL_START,sign)
from .collect import reconstruct,metrics
from ..support import check


def mock(counts,start=None,group="normal"):
    if start is None:
        start=[7]*M
    data=[]
    for j,x in enumerate(start):
        d=[OBS.pack(tag(group),j,x,WAIT).hex()]
        if counts:
            d.append(OBS.pack(tag(group),j,x,counts[j]).hex())
        data.append(d)
    return data


class Live(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual((FULL_CUT,FULL_START),(54383,90))
        self.assertEqual(sign(M*B,FULL_CUT-1,FULL_CUT),0)
        a=[3626]*8+[3625]*7
        self.assertEqual(sum(a),FULL_CUT)
        _,arms=reconstruct(mock(a),"normal")
        self.assertEqual(arms["primary"],4)
        self.assertTrue(all(arms["without_"+str(j)]==4 for j in range(M)))
        a[0]-=1
        _,arms=reconstruct(mock(a),"normal")
        self.assertEqual(arms["primary"],0)
        self.assertEqual(arms["without_0"],4)
        self.assertEqual(arms["without_1"],0)
        _,z=reconstruct(mock([B-x for x in a],[1]*M),"normal")
        self.assertTrue(all(z["without_"+str(j)]==-arms["without_"+str(j)] for j in range(M)))

    def test_dependency(self):
        data=mock([3700]*M)
        p,_=reconstruct(data,"normal")
        r,_=reconstruct(data,"normal")
        with self.assertRaises(ValueError):
            p.use(r.decide())
        old=p.decide()
        p.revoke(8)
        with self.assertRaises(ValueError):
            p.use(old)
        with self.assertRaises(ValueError):
            p.revoke(7)
        with self.assertRaises(ValueError):
            r.receive(2,bytes.fromhex(data[2][1]))
        for amendment in (b"",b"abcd",OBS.pack(tag("normal"),1,5,WAIT),
                          OBS.pack(tag("inverted"),0,5,WAIT),
                          OBS.pack(tag("normal"),0,9,WAIT)):
            g=Round("normal")
            with self.assertRaises(ValueError):
                g.receive(0,amendment)
            with self.assertRaises(ValueError):
                g.seal()
        data[1][1]=OBS.pack(tag("normal"),1,7,B).hex()
        with self.assertRaises(ValueError):
            reconstruct(data,"normal")
        p,a=reconstruct(mock([],start=[4]*M),"normal")
        self.assertFalse(p.advance)
        self.assertEqual(a["primary"],0)
        self.assertEqual(a["majority"],4)
        with self.assertRaises(ValueError):
            p.receive(0,OBS.pack(tag("normal"),0,4,10))

    def test_direction(self):
        x=Node(2)
        self.assertTrue(x.choose(1))
        with self.assertRaises(ValueError):
            x.accept(0,1,0,True,False)
        x.accept(0,1,0,True,True)
        self.assertTrue(x.choose(0))
        self.assertEqual(x.hits,0)
        with self.assertRaises(ValueError):
            x.accept(0,1,0,False,True)
        for j in range(1,8):
            x.accept(j,1,0,False,True)
        self.assertEqual(x.hits,7)
        self.assertFalse(x.choose(1))
        self.assertEqual(x.record("normal"),OBS.pack(tag("normal"),2,7,WAIT))

    def test_meter(self):
        d=dict(j=0,n=2,hits=1,atoms=[[0,0,0,0,14],[20,1,1,1,1],[40,1,-1,1,1],
                                   [34,0,0,0,1]],
               meter=dict(arrivals=17,successes=2,reversed=1,fee_units=94,attempts=3,failed=1))
        m=metrics([d])
        r=m["scores"]
        self.assertEqual(r["adaptive"]["at_zero"],(1600-94)*4-20*34-32*18)
        self.assertGreater(r["adaptive"]["at_zero"],r["straight"]["at_zero"])
        d["meter"]["fee_units"]-=1
        with self.assertRaises(ValueError):
            metrics([d])
