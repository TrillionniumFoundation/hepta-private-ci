from unittest import TestCase

from ..direct_bitpack.codec import TYPE,receive as read,reference
from ..direct_history.wire import ACK
from ..direct_process.test_process import sample
from ..direct_rotate.schedule import SWITCH
from ..direct_schur.project import DIRECTION,INSTALL,TERMS
from ..direct_shards.wire import frame
from ..transport.client import pair
from ..transport.frames import transmit
from .protocol import Channel,Position,announced,plan
from .reference import reference_paths


def waiting(sock):
    ch = Channel(sock,2,4,2,True)
    ch.mark(TYPE,2,bytes(156))
    ch.mark(DIRECTION,1,bytes(144))
    ch.mark(TERMS,1,bytes(27))
    ch.mark(INSTALL,1,bytes(23)+SWITCH.pack(4,0,0))
    return ch


class Checks(TestCase):
    def test_acknowledgment(self):
        a,b = pair()
        with a,b:
            ch = waiting(b)
            with self.assertRaises(ValueError):
                ch.export()
            transmit(a,4,2,ACK,2,1,b"\x01")
            with self.assertRaises(ValueError):
                ch.take()
            a.close()
            with self.assertRaises(EOFError):
                ch.take()
            with self.assertRaises(ValueError):
                ch.export()
        a,b = pair()
        with a,b:
            ch = waiting(b)
            transmit(a,4,2,ACK,2,1,b"\x04")
            ch.take()
            self.assertTrue(ch.export())

    def test_identity(self):
        for version,node in ((2,2),(3,5)):
            a,b = pair()
            with a,b:
                ch = Channel(b,2,3,1,True)
                transmit(a,version,1,TYPE,node,1,bytes(156))
                with self.assertRaises(ValueError):
                    ch.take()
        notice = Position(2,3,20,10)
        for bad in ((0,40,30),(1,2,1),(8,0,0),(3,0,1)):
            with self.assertRaises(ValueError):
                announced(notice,"price",3,SWITCH.pack(*bad))
        with self.assertRaises(ValueError):
            announced(notice,"cycle",3,SWITCH.pack(4,20,20))
        with self.assertRaises(ValueError):
            read("python",frame(TYPE,2,1,bytes(155),bits=4,seq=1),2,1,{"python":reference})

    def test_solvency(self):
        with self.assertRaises(ValueError):
            plan(Position(0),"price",1,[500]*7+[199],[200]*8)
        with self.assertRaises(ValueError):
            plan(Position(0),"price",1,[483]*8,[200]*8)
        state,fee = plan(Position(7),"price",1,[484]*8,[200]*8)
        self.assertEqual(state,Position(0,128,0,0))
        self.assertEqual(fee,3388)
        actual,_ = plan(Position(0),"price",1,[600]*7+[500],[200]*8)
        self.assertEqual(actual.root,7)

    def test_reference(self):
        routes = reference_paths(sample())
        for start,choices in enumerate(routes):
            for mode,(path,result) in choices.items():
                self.assertEqual(len(path),4)
                self.assertEqual(path[0].root,start)
                self.assertEqual(result["pairs"],7 if mode=="fixed" else 22)
                self.assertEqual(len(result["margins"]),3 if mode=="price" else 0)
                self.assertEqual(len({x.root for x in path}),1 if mode=="fixed" else 4)
                self.assertEqual(sum(result["bill"].values()),sum(row[3] for row in result["ledger"]))
