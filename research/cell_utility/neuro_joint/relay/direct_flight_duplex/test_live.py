from types import SimpleNamespace
from unittest import TestCase
import socket
from ..direct_flight_half.test_half import EDGES
from ..direct_flight_mesh.model import Work
from .audit import oracle,RESERVE,MODES
from .stream import Wire,choose
from ..direct_flight_socket.protocol import encode,decode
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
            self.assertIsNone(peer["credit"])
            self.assertEqual(peer["authorized"],mode!="full")

    def test_terminal(self):
        task = SimpleNamespace(edges=EDGES,next={t:set(range(32)) for t in range(1,145)},
                               tables=[{0:1,1:2} for _ in range(12)])
        active = {0:0,1:0}
        a,b = socket.socketpair()
        with a,b:
            root,peer = Wire(a,0,1,task,"single"),Wire(b,1,0,task,"single")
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
        for mode,saving in (("single",30),("full",0)):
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
        self.assertEqual(oracle(sample,"single")[1:],(47,19,2,0,0,39))
        self.assertEqual(oracle(sample,"retry")[1:],(24,0,1,0,1,24))
        self.assertEqual(oracle(sample,"lost")[1:],(19,19,1,1,0,0))
        self.assertEqual(oracle(sample,"piece")[1:],(43,17,2,0,0,39))
        self.assertEqual(oracle(sample,"split_drop")[1:],(27,9,2,0,0,39))
        self.assertEqual(oracle(sample,"outage")[1:],(9,9,1,1,0,0))

    def test_setup(self):
        task = SimpleNamespace(edges=EDGES,credit=30)
        tag = bytes(32)
        hello = encode(5,0,1,tag,0,None)
        _,receipt = decode(5,0,1,tag,0,hello)
        a,b = socket.socketpair()
        with a,b:
            peer = Wire(b,1,0,task,"single")
            a.sendall(hello)
            a.shutdown(socket.SHUT_WR)
            with self.assertRaises(EOFError):
                peer.consume(5,tag)
            self.assertFalse(peer.ready)
        for suffix,cause in ((b"",EOFError),(bytes([0]),ValueError)):
            a,b = socket.socketpair()
            with a,b:
                root = Wire(a,0,1,task,"single")
                b.sendall(receipt+suffix)
                b.shutdown(socket.SHUT_WR)
                with self.assertRaises(cause):
                    root.publish(5,tag)
                self.assertFalse(root.ready)

    def test_recurrence(self):
        task = SimpleNamespace(edges=EDGES,next={1:set(range(32))},tables=[{0:1,1:2}])
        active = {0:0,1:0}
        for name in ("together","piece","write","split","split_drop","outage","single","lost"):
            a,b = socket.socketpair()
            with a,b:
                root,peer = Wire(a,0,1,task,name),Wire(b,1,0,task,name)
                root.credit = root.minimum = 30
                root.authorized = peer.authorized = True
                peer.send_map(1,((),{},{}),active)
                targets = root.resolve(1,active)
                self.assertEqual(targets,{} if name in ("lost","write","outage") else {0:1,1:2})
                self.assertEqual(root.credit,30-root.cost)
                self.assertEqual(peer.count["map"],[4 if name in ("together","piece","write") else 2,1])
                self.assertEqual(peer.count["resend"],[2,1] if name in ("split","split_drop","outage") else [0,0])

    def test_bad_copy(self):
        for mode in ("together","piece","write","split","split_drop","outage"):
            with self.assertRaises(ValueError):
                choose(mode,bytes([1,2,1,3]))
        task = SimpleNamespace(edges=EDGES,next={1:set(range(32))})
        a,b = socket.socketpair()
        with a,b:
            root = Wire(a,0,1,task,"together")
            root.credit = root.minimum = 30
            root.authorized = True
            b.sendall(bytes([1,2]))
            b.shutdown(socket.SHUT_WR)
            with self.assertRaises(EOFError):
                root.resolve(1,{0:0,1:0})
            self.assertEqual(root.credit,17)
            self.assertEqual(root.savings,0)
            self.assertFalse(root.authorized)
