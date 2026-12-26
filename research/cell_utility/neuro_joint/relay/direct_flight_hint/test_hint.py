from unittest import TestCase
from ..direct_flight_synergy.links import Request,INF
from ..direct_flight_half.test_half import A,B,D,EDGES,cells
from ..direct_flight_half.front import offers
from .history import Memory,price,index
from .wire import encode,decode,send,MARKER
from .relay import Directed


def history():
    old = cells()
    old[1].add([B])
    memo = [Memory() for _ in range(8)]
    for i,m in enumerate(memo):
        m.close(0,old[i])
    return memo


def sync(service,current,h,t=13,reverse=False):
    p = [offers(c,EDGES) for c in current]
    scored = [m.screen(r[0],EDGES) for m,r in zip(h,p,strict=True)]
    service.sync(t,current,EDGES,p,scored,[index(c.legs) for c in current],reverse)


class Trial(TestCase):
    def test_history(self):
        m = Memory()
        c = cells()
        c[1].add([A,D])
        r = offers(c[1],EDGES)[0]
        self.assertTrue(r)
        self.assertFalse(m.screen(r,EDGES)["past"])
        c[1].add([B])
        m.close(0,c[1])
        self.assertEqual(m.screen(r,EDGES),dict(past=r,last=r,wrong=[]))
        m.close(1,c[0])
        self.assertEqual(m.screen(r,EDGES),dict(past=r,last=[],wrong=[]))
        with self.assertRaises(ValueError):
            m.close(1,c[0])
        for b in ((*B[:2],2999,*B[3:]),(*B[:-2],65,90),(*B[:4],2,0,0)):
            self.assertEqual(price(r[0],EDGES,index([b])),INF)
        self.assertEqual(price(r[0],EDGES,index([B])),95)
        back = (0,1,3,3000,60,100)
        self.assertEqual(price(back,EDGES,index([A])),95)
        self.assertEqual(price(back,EDGES,index([(*A[:3],301,*A[4:])])),INF)

    def test_frame(self):
        row = (383,1,19,86398,65534,65535)
        for records in ([],[row]):
            for n in (0,1,2,3,4,384):
                vals = {k:65535-k for k in range(n)}
                parts,aid,f,used,b = send(143,records,vals,{})
                self.assertEqual((parts,aid,f,b),(tuple(records),vals,{},0))
                self.assertEqual(used,(3+8*len(records)+4*n) if records or n else 0)
                send(1,records,{},vals)
        raw,_ = encode(1,[row],{0:65535},{7:45},1)
        for broken in (raw[:-1],raw+b" ",bytes([MARKER,130,1])+raw[3:11]+b"\x01\x80"+raw[13:],
                       bytes([MARKER,128,0])+raw[15:]):
            with self.assertRaises(ValueError):
                decode(1,broken)
        with self.assertRaises(ValueError):
            decode(12,raw)
        with self.assertRaises(ValueError):
            send(1,[],{3:1},{3:2})

    def test_reply(self):
        q = Request(8*56+4,0,0,1,120)
        c,h = cells(),history()
        c[1].add([A,D])
        c[2].add([B])
        a = Directed("past_notify")
        sync(a,c,h)
        self.assertFalse(a.public)
        self.assertFalse(a.sale(q,1,120))
        self.assertEqual(a.counts["down_bytes"],66)
        self.assertEqual(a.counts["half_bytes"],11)
        self.assertFalse(a.seen[1])
        sync(a,c,h,14)
        self.assertEqual(a.counts["half_bytes"],18)
        self.assertEqual(a.counts["response_updates"],1)
        self.assertEqual(a.public,{0:95})
        self.assertEqual(a.sale(q,1,120),6)
        self.assertEqual(a.counts["controls"],54)
        self.assertEqual(a.finish()["rewards"],[0,4000,4000]+[0]*5)
        for mode in ("past_private","wrong_notify"):
            alt = Directed(mode)
            sync(alt,c,h)
            sync(alt,c,h,14)
            self.assertFalse(alt.public)
        a.reset()
        self.assertFalse(a.source or any(a.seen) or a.public)
        sync(a,c,h,23)
        self.assertFalse(a.source)
        self.assertEqual(a.counts["terminal"],1)

    def test_no_historic_quote(self):
        c,h = cells(),history()
        c[1].add([A,D])
        a = Directed("last_notify")
        for t in range(13,24):
            sync(a,c,h,t)
        self.assertFalse(a.public)
        self.assertEqual(a.finish()["counts"][4],1)

    def test_supersede(self):
        c,h = cells(),history()
        c[1].add([A,D])
        c[2].add([B])
        a = Directed("past_notify")
        sync(a,c,h)
        c[2].add([A,D])
        sync(a,c,h,14,True)
        self.assertEqual(a.owners,{0:4})
        self.assertEqual(a.counts["answer_bytes"],0)
