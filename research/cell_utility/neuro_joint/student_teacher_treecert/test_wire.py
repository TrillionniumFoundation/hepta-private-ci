from socket import socketpair
from unittest import TestCase

from . import wire as w
from ..student_teacher_cert import core as c


class TestPeers(TestCase):
    def test_codec(self):
        numbers=([0,-1,1,2**66+4,-2**66-4]*17)
        self.assertEqual(w.unpack_residual(w.encode_residual(numbers)),numbers)
        q=list(range(-42,43))
        f=[-3]*85
        wire=c.encode(q,f,28)
        self.assertEqual(w.weighted(wire),[x*w.S-3 for x in q])

    def test_frames(self):
        first,second=socketpair()
        with first,second:
            down=w.Link(first,True)
            up=w.Link(second,False)
            cmd=(w.COLD,24,0,1,2,0,0)
            down.send(cmd)
            self.assertEqual(up.receive(),(cmd,b"",0))
            raw=w.GRAM.pack(*[123]*w.SIZE)
            up.send(cmd,raw,123)
            self.assertEqual(down.receive(),(cmd,raw,123))
            self.assertLess(up.totals[w.category(cmd)]["payload"],len(raw))

    def test_gram(self):
        x=[[(0,1),(1,2),(84,3)],[(2,4),(84,1)]]
        cases=list(zip(x,(1,0)))
        gs=w.pack_stats(cases)
        self.assertEqual(gs[:3],[1,2,0])
        self.assertEqual(gs[84],3)
        self.assertEqual(gs[85],4)
        self.assertEqual(gs[169],16)
        self.assertEqual(gs[w.SIZE-86],10)
        self.assertEqual(gs[-1],3)
        self.assertEqual(w.residual(cases,[0]*w.N),[-v*w.S*w.Q for v in gs[-w.N:]])

    def test_routing(self):
        for index in range(1,25):
            at=0
            steps=0
            while at!=index:
                at,=w.branch(at,index)
                steps+=1
            self.assertEqual(steps,(index+1).bit_length()-1)

    def test_replace(self):
        def build(slot,src,x):
            return w.FIXTURE.pack(slot,src,1)+bytes([x]+[0]*84+[1])
        raw=b"".join(build(slot,i,slot+i) for slot in (0,1) for i in range(3))
        device=w.Owner(1,raw)
        frame=(w.COLD,1,0,0,2,0,0)
        stats,mask=device.evaluate(frame,b"")
        self.assertEqual(mask,1)
        diff,_=device.evaluate((w.CACHED,1,0,0,2,1,0),b"")
        self.assertEqual(w.add(diff,device.bases[0]),stats)
        self.assertEqual(stats[0],5)
