import socket
import unittest
from threading import Thread
from ..direct_compose_schema.codec import Codec
from ..direct_compose_rank.candidate import Candidate
from ..direct_compose_exit.force import Controller
from ..direct_compose_needed.replay import provider
from ..direct_compose_needed.request import dispatch
from .wire import connection,Stream,MODES,BEGIN,ACK,END,FIN,DECISION
from .parent import group_call
from .worker import serve
from prefix import encoded


def sample():
    weights = {k:dict(normal=[0]*n) for k,n in (("local",13),("parity",21),("state",21))}
    weights["state"]["normal"][13:15] = [1,1]
    return Controller(dict(order=(0,1,2),models=weights))


class Test(unittest.TestCase):
    def test_transports(self):
        group = tuple(Candidate(1,1,False,False,encoded([["table","id",v]]))
                  for v in ('{"x": 0}','{"x": 1}','{"x": 0}'))
        route = (0,lambda _:1)
        for transport in ("tcp","unix"):
            peers,threads,workers = [],[],[]
            codec = Codec(encoded(["x"]))
            try:
                for v in group:
                    a,b = connection(transport)
                    node = Stream(b)
                    workers.append(node)
                    peers.append(Stream(a))
                    worker = Thread(target=serve,args=(node,None,[None],Codec(encoded(["x"])),[v]),daemon=True)
                    threads.append(worker)
                    worker.start()
                ctrl = sample()
                expected = dispatch(ctrl,"state_normal","attached",route,provider(group))
                for mode in MODES:
                    for p in peers:
                        p.send(bytes([BEGIN,MODES.index(mode)]))
                        self.assertEqual(p.code(),ACK)
                    active,winner,got,counts = group_call(0,ctrl,route,peers,codec,mode)
                    self.assertEqual((active,winner,counts),expected)
                    self.assertEqual(winner,0)
                    self.assertEqual(len(active),3)
                    for k,(_,data) in got.items():
                        if data is not None:
                            self.assertEqual(group[k].delta,data)
                    for p in peers:
                        p.message(END)
                        self.assertEqual(p.code(),END)
                for p in peers:
                    p.message(FIN)
                    self.assertEqual(p.code(),FIN)
                for t in threads:
                    t.join(5)
                    self.assertFalse(t.is_alive())
                for p,q in zip(peers,workers,strict=True):
                    self.assertEqual(p.counts(),q.counts()[::-1])
            finally:
                for p in peers+workers:
                    p.peer.close()

    def test_eof(self):
        a,b = connection("unix")
        b.close()
        with a,self.assertRaises(EOFError):
            Stream(a).receive(1)

    def test_bounds(self):
        with self.assertRaises(ValueError):
            group_call(DECISION,sample(),(0,lambda _:1),[None]*3,None,"raw")
