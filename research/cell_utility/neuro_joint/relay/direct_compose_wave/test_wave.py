import unittest
from itertools import product
from threading import Thread
from prefix import encoded
from ..direct_compose_rank.candidate import Candidate
from ..direct_compose_loop.wire import connection,BEGIN,END,ACK,DECISION,GET,FIN
from ..direct_compose_schema.codec import Codec
from ..direct_compose_exit.force import Controller
from .wire import Counted,encode
from .parent import ARMS,queue
from .planner import Task,OPEN,reference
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
    def test_all_prefixes(self):
        rng = fixtures()
        ctrl = sample()
        for order in ((0,lambda _:1),(1,lambda _:0),(2,lambda _:1)):
            for group in product(rng,repeat=3):
                events,outcome,_ = reference(ctrl,order,group)
                q = Task(0,ctrl,order)
                for slot,code,data in events:
                    self.assertEqual(q.pending,(slot,code))
                    q.advance(data)
                self.assertEqual(q.answer,outcome)
                self.assertEqual(q.events,events)

    def test_errors(self):
        book = fixtures()
        b = Active(book.__getitem__,len(book),Codec(),"raw")
        b.apply(1,OPEN)
        b.apply(1,GET)
        for i,k in ((1,OPEN),(1,GET),(1,DECISION),(3,GET),(8,OPEN)):
            with self.assertRaises(ValueError):
                b.apply(i,k)
        with self.assertRaises(ValueError):
            b.finish()
        b.apply(1,ACK)
        b.apply(1,DECISION)
        b.finish()
        for c in (OPEN,GET,ACK,DECISION):
            with self.assertRaises(ValueError):
                b.apply(1,c)
        for commands in ([],[(DECISION,OPEN)],[(0,OPEN)]*65):
            with self.assertRaises(ValueError):
                encode(commands)
        self.assertEqual(len(encode([(k,c) for k in range(32) for c in (ACK,DECISION)])),129)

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
            for mode,width in ARMS:
                for peer in peers:
                    peer.send(bytes([BEGIN,int(mode=="zlib")+2*int(width>0)]))
                for peer in peers:
                    self.assertEqual(peer.code(),ACK)
                got,row = queue(peers,ctrl,order,Codec(),mode,width,len(groups))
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
