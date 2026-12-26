from io import BytesIO
from unittest import TestCase
from types import SimpleNamespace
import socket
from ..direct_flight_half.test_half import EDGES
from ..direct_flight_meter.codec import SUPPORT
from ..direct_flight_windowcode.codec import frame
from ..direct_flight_phase.command import issue
from ..direct_flight_mesh.model import Work
from ..direct_flight_desk.wire import resolve
from .stream import Wire,read_item
from .workers import launch


class Streaming(TestCase):
    def test_price_boundaries(self):
        due = set(range(32))
        part = (0,0,3,300,35,100)
        wide = (1,1,3,3000,400,16380)
        for up,p,a in ((True,(),{}),(False,(part,),{}),(True,(wide,),{}),
                       (True,(part,),{38:2}),(False,(part,wide),{})):
            for n in range(33):
                for amount in (0,65535):
                    full = {k:amount for k in range(n)}
                    raw = frame(1,EDGES,up,p,a,full,1<<383,due)
                    stream = BytesIO(raw+b"\xf1")
                    data = read_item(1,1,up,EDGES,due,stream.read)
                    self.assertEqual(data,("data",p,a,full,1<<383))
                    self.assertEqual(stream.read(),b"\xf1")
                    with self.assertRaises(ValueError):
                        read_item(1,1,up,EDGES,due,BytesIO(raw[:-1]).read)

    def test_terminal_and_control(self):
        stream = BytesIO(SUPPORT.encode(12,5)+b"\xff")
        self.assertEqual(read_item(1,12,False,EDGES,set(),stream.read),("data",(),{},{},5))
        self.assertEqual(stream.read(),b"\xff")
        command = ("request",9,4,120)
        raw = issue(1,1,*command)
        self.assertEqual(read_item(1,1,True,EDGES,set(),BytesIO(raw).read),command)
        self.assertEqual(resolve(3,{0:20},bytes([2,3]),False),({},b"\xff"))

    def test_broken_status(self):
        task = SimpleNamespace(edges=EDGES,next={2:set(range(32))})
        a,b = socket.socketpair()
        try:
            lane = Wire(b,1,0,task,"next")
            lane.status.open(1)
            a.sendall(SUPPORT.encode(2,0))
            a.shutdown(socket.SHUT_WR)
            with self.assertRaisesRegex(EOFError,"missing scheduler confirmation"):
                lane.get(2)
            with self.assertRaises(ValueError):
                lane.status.end()
        finally:
            a.close()
            b.close()

    def test_idle(self):
        work = [Work(0,EDGES) for _ in range(8)]
        for q in work:
            q.next = {t:set(range(32)) if t%12 else set() for t in range(1,145)}
            q.retired = {t:set() for t in q.next}
        work[1].tables = [{} for _ in range(12)]
        rows,_ = launch(work,"next",False)
        self.assertEqual(len(rows),8)
        self.assertEqual(rows[0]["sales"],[])
        self.assertEqual(rows[0]["links"]["1"]["queries"],0)
