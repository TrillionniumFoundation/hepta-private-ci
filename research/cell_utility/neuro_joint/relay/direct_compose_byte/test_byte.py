import unittest
from itertools import product
from threading import Thread
from prefix import encoded
from ..direct_compose_rank.candidate import Candidate
from ..direct_compose_loop.wire import connection,BEGIN,END,ACK,DECISION,GET,FIN
from ..direct_compose_schema.codec import Codec
from ..direct_compose_exit.force import Controller
from ..direct_compose_wave.wire import Counted
from .compact import Context,FORMATS,Reader
from .parent import ARMS,queue
from ..direct_compose_wave.planner import Task,OPEN,reference
from .worker import Active,serve


def sample():
    weights = {k:dict(normal=[0]*n) for k,n in (("local",13),("parity",21),("state",21))}
    weights["state"]["normal"][13:15] = [1,1]
    weights["state"]["normal"][3] = -2
    return Controller(dict(order=(0,1,2),models=weights))


def fixtures():
    return [Candidate(0,0,False,False,encoded([]))]+[
        Candidate(1,1,flag,False,encoded([["table","id",v]]))
        for flag in (False,True) for v in ("a","b","cc")]


class Test(unittest.TestCase):
    def external(self,fmt,size,blocks):
        a,b = Context(fmt,size),Context(fmt,size)
        data = []
        for block in blocks:
            v = a.encode(block)
            if not block:
                self.assertEqual(v,b"")
                continue
            data.append(v)
        stream = iter(b"".join(data)+bytes([END]))
        for block in blocks:
            if block:
                self.assertEqual(block,b.decode(stream.__next__))
        self.assertIsNone(b.decode(stream.__next__))
        with self.assertRaises(StopIteration):
            next(stream)
        a.close()
        b.close()
        self.assertEqual(a.escapes,b.escapes)
        return sum(map(len,data)),a.escapes

    def test_all_positions(self):
        for k in range(240):
            for winner in range(3):
                records = [[(k,op)] for op in (OPEN,GET,ACK,DECISION+winner)]
                for fmt in FORMATS:
                    n,e = self.external(fmt,240,records)
                    self.assertEqual((n,e),{"phase":(4+int(k>=124),int(k>=124)),
                                            "count":(8,0),"indexed":(12,0)}[fmt])

    def test_max_gap(self):
        records = [[(k,op)] for k in (124,220) for op in (OPEN,DECISION)]
        self.assertEqual(self.external("phase",240,records),(6,2))
        full = [[(k,op) for k in range(32)] for op in (OPEN,GET)]
        full.append([(k,op) for k in range(32) for op in (ACK,DECISION+2)])
        for fmt in FORMATS:
            self.assertEqual(self.external(fmt,32,[[],[]]),(0,0))
            self.assertEqual(self.external(fmt,32,full)[0],{"indexed":259,"count":131,"phase":128}[fmt])

    def test_invalid(self):
        for fmt in FORMATS:
            c = Context(fmt,33)
            for k,op in ((0,GET),(33,OPEN)):
                with self.assertRaises(ValueError):
                    c.accept(k,op,True)
            c.accept(31,OPEN,True)
            for k,op in ((31,ACK),(31,OPEN),(32,OPEN)):
                with self.assertRaises(ValueError):
                    c.accept(k,op,False)
            c.accept(31,GET,True)
            with self.assertRaises(ValueError):
                c.accept(31,DECISION,True)
            with self.assertRaises(ValueError):
                c.close()
        for fmt,body in (("indexed",[0]),("count",[1,0]),("count",[128]),("phase",[126,12]),
                         ("phase",[127]),("phase",[126,240])):
            with self.assertRaises(ValueError):
                Context(fmt,240).decode(iter(body).__next__)

    def test_fragments(self):
        class Fragment:
            def __init__(self,blob):
                self.it = iter(blob)
                self.got = 0
                self.peer = self
            def recv(self,n):
                return bytes([next(self.it)])
        for fmt in FORMATS:
            a,b = Context(fmt,240),Context(fmt,240)
            blocks = [[(224,OPEN),(239,OPEN)],[(224,GET),(239,DECISION)],[(224,ACK),(224,DECISION)]]
            data = b"".join(a.encode(v) for v in blocks)+bytes([END])
            source = Reader(Fragment(data))
            self.assertEqual([b.decode(source.byte) for _ in blocks],blocks)
            self.assertIsNone(b.decode(source.byte))
            self.assertEqual(source.reads,len(data))
            b.close()

    def test_interleaved(self):
        groups = list(product(fixtures(),repeat=3))[::5]
        order = (0,lambda _:1)
        ctrl = sample()
        audit = [reference(ctrl,order,g)[:2] for g in groups]
        nodes,workers,peers = [],[],[]
        try:
            for slot in range(3):
                left,right = connection("tcp")
                peers.append(Counted(left))
                node = Counted(right)
                nodes.append(node)
                fetch = lambda k,i=slot:groups[k][i]
                w = Thread(target=serve,args=(node,fetch,len(groups),Codec()),daemon=True)
                workers.append(w)
                w.start()
            for mode,fmt in ARMS:
                for peer in peers:
                    peer.send(bytes([BEGIN,int(mode=="zlib")+2*FORMATS.index(fmt)]))
                for peer in peers:
                    self.assertEqual(peer.code(),ACK)
                got,row = queue(peers,ctrl,order,Codec(),mode,fmt,len(groups))
                self.assertEqual(got,audit)
                self.assertGreaterEqual(row["ordered_ns"][0],row["ready_ns"][0])
                for peer in peers:
                    peer.message(END)
                    self.assertEqual(peer.code(),END)
            for peer in peers:
                peer.message(FIN)
                self.assertEqual(peer.code(),FIN)
            for w in workers:
                w.join(10)
                self.assertFalse(w.is_alive())
            for node,peer in zip(nodes,peers,strict=True):
                self.assertEqual(node.counts(),peer.counts()[::-1])
        finally:
            for node in nodes+peers:
                node.peer.close()
