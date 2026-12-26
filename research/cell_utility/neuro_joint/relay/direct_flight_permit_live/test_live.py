from types import SimpleNamespace
from unittest import TestCase
import socket
from ..direct_flight_half.test_half import EDGES
from ..direct_flight_mesh.model import Work
from .audit import oracle,RESERVE,MODES
from .stream import Wire
from .peer import barrier
from .workers import launch


class Streams(TestCase):
    def test_idle(self):
        work = [Work(0,EDGES) for _ in range(8)]
        for q in work:
            q.next = {t:set(range(32)) if t%12 else set() for t in range(1,145)}
            q.retired = {t:set() for t in q.next}
        work[1].tables = [{} for _ in range(12)]
        for mode in MODES:
            work[0].credit = RESERVE[mode]
            rows,_ = launch(work,mode,False)
            self.assertEqual(len(rows),8)
            self.assertEqual(rows[0]["sales"],[])
            self.assertEqual(rows[0]["links"]["1"]["queries"],0)
            peer = rows[1]["links"]["0"]
            self.assertEqual(peer["credit"],11 if mode=="amount" else None)
            self.assertEqual(peer["authorized"],mode not in ("empty","full"))

    def test_terminal(self):
        task = SimpleNamespace(edges=EDGES,next={t:set(range(32)) for t in range(1,145)},
                               tables=[{0:1,1:2} for _ in range(12)])
        active = {0:0,1:0}
        a,b = socket.socketpair()
        with a,b:
            root,peer = Wire(a,0,1,task,"permit"),Wire(b,1,0,task,"permit")
            root.authorized = peer.authorized = True
            root.credit = root.minimum = 11
            for t in range(1,145):
                peer.data(t,((),{},{}),0)
                self.assertEqual(root.get(t)[0],"data")
                root.data(t,((),{},active if t==143 else {}),0)
                self.assertEqual(peer.get(t)[0],"data")
                if t==143:
                    peer.send_map(143,((),{},{}),active)
                    self.assertEqual(root.resolve(t,active),{0:1,1:2})
                    root.publish_credit(143,24)
                    self.assertFalse(peer.authorized)
            peer.status.end()
            self.assertTrue(peer.authorized)
            self.assertEqual(peer.status.terminal,1)
            self.assertEqual(root.acks,1)
            self.assertEqual(root.credit,24)

    def test_priced_barrier(self):
        for mode,saving in (("permit",30),("full",0)):
            seen = []
            tape = SimpleNamespace(retired={1:set()},next={1:set(range(32))})
            local = SimpleNamespace(tape=tape, public={}, install=lambda *a:None)
            root = SimpleNamespace(local=local,open=lambda t:None,owners={0:1,1:1},
                merge=lambda t,bids:({0:0,1:0},{j:() for j in range(8)}))
            lanes = {j:SimpleNamespace(get=lambda t:("data",(),{},{},0),
                        data=lambda *a:None,resolve=lambda t,final:{0:2,1:2},
                        publish_credit=lambda t,gross:seen.append(gross))
                     for j in range(1,8)}
            self.assertEqual(barrier(root,lanes,1,0,0,None,((),{},{}),mode),0)
            self.assertEqual(seen,[saving])

    def test_budget(self):
        sample = [(1,6,2,24),(2,3,2,15)]
        self.assertEqual(oracle(sample,"permit")[1:],(28,0,2,0,0,39))
        self.assertEqual(oracle(sample,"retry")[1:],(24,0,1,0,1,24))
        self.assertEqual(oracle(sample,"drop")[1:],(19,19,1,1,0,0))
        self.assertEqual(oracle(sample,"empty")[1:],(10,10,0,0,1,0))
