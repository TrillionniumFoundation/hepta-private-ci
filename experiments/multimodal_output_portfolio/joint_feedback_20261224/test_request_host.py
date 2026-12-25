"""No data or binaries needed to verify the acknowledgement state machine."""
import unittest

from request_run import LocalPeer,simulate
from request_host import Dispatch,sense


class Inputs:
    def __init__(self):
        self.events=[]
        self.active=False

    def read(self,t,i):
        self.events.append((t,i))
        if (t>=3)!=self.active:
            raise AssertionError("reader timing")
        if t==0:
            return 2,.1,.2,.3
        return 2


class Program:
    def __init__(self,buy=1,use=1):
        self.buy,self.use=buy,use
        self.table={}
        for b in (4,2):
            u=0
            for t in range(4):
                u=u*32+2
                self.table[t,u,b]=[1]*4+[0.]*43+[.01]*3

    def order(self,*args):
        return self.buy

    def forward(self,*args):
        return self.use


class Alter(LocalPeer):
    def __init__(self,change):
        super().__init__(0)
        self.change=change

    def sendall(self,data):
        super().sendall(data)
        if len(self.sent)==1:
            self.buf=self.change(self.buf)


class TestDispatch(unittest.TestCase):
    def test_bad_acknowledgement(self):
        for f in (lambda s:b"",lambda s:s[:2],lambda s:b"\x02\x01\x01",lambda s:b"\x02\0\0",
                  lambda s:b"\x01"+s[1:],lambda s:s+s,lambda s:s+b"\0"):
            q=Dispatch(Inputs(),Program(),sense)
            with self.assertRaises(ValueError):
                q.deliver(Alter(f))
            self.assertTrue(q.closed)
            with self.assertRaises(ValueError):
                q.deliver(LocalPeer(0))
            self.assertEqual(q.wire.events,[(0,0),(1,0),(2,0)])
            self.assertEqual(q.results,[])

    def test_replay(self):
        q=Dispatch(Inputs(),Program(),sense)
        q.deliver(LocalPeer(0))
        with self.assertRaises(ValueError):
            q.deliver(LocalPeer(0))
        self.assertEqual(len(q.results),1)
        self.assertEqual(len(q.wire.events),5)
        with self.assertRaises(ValueError):
            q.settle()

    def test_wrong_index_or_state(self):
        q=Dispatch(Inputs(),Program(),sense)
        with self.assertRaises(ValueError):
            q.deliver(LocalPeer(1))
        self.assertEqual(q.wire.events,[])
        q=Dispatch(Inputs(),Program(),lambda *x:2048)
        with self.assertRaises(ValueError):
            q.deliver(LocalPeer(0))
        self.assertEqual(q.wire.events,[(0,0),(1,0),(2,0)])

    def test_all_fees(self):
        prior=None
        for pay,send in ((0,0),(1,0),(1,1)):
            q=Dispatch(Inputs(),Program(pay,send),sense)
            stats=simulate(q)
            self.assertEqual(stats["paid_reads"],pay*84)
            self.assertEqual(stats["retained"],84*256-pay*14*(1+4+16+64+256))
            self.assertEqual(stats["sent"],[send*14]*6)
            if prior is not None:
                self.assertEqual(prior,[x["rows"] for x in q.results])
            prior=[x["rows"] for x in q.results]
            with self.assertRaises(ValueError):
                q.deliver(LocalPeer(84))


if __name__=="__main__":
    unittest.main()
