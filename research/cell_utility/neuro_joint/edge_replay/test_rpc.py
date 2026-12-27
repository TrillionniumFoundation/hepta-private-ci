"""Stale, reordered, cross-sequence, damaged and unverifiable numerical receipts."""
import unittest
import numpy as np

from . import events,rpc
from ..adaptive.compare import edge_map


class MessageTest(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(1225)
        self.rows=events.Events(rng.integers(0,2,(31,64),dtype=np.uint8),
                                rng.choice([-1.,1.],31),np.array([2]*15+[1],np.int32),
                                np.array([1]*14+[2],np.int32),4).valid()
        self.p=np.zeros(385)
        self.report={"objective":15.,"target":17.,"reached":True}
        self.key=bytes(32)

    def emit(self,v):
        packet=rpc.send(self.rows,v)
        out=rpc.finish(packet,v,self.rows,self.key,self.p,self.report)
        return (packet,out,v,self.rows,self.key,self.p,self.report)

    def test_recover(self):
        v,data=rpc.read(self.emit(7)[0])
        self.assertEqual(v,7)
        self.assertEqual(data.anchors,self.rows.anchors)
        for attr in ["raw","y","lengths","sessions"]:
            np.testing.assert_array_equal(getattr(data,attr),getattr(self.rows,attr))
        expected=rpc.ASK.size+rpc.DIGEST+4*31+9*31
        self.assertEqual(len(rpc.send(data,v)),expected)

    def test_order(self):
        receiver=rpc.Receiver()
        with self.assertRaises(ArithmeticError):
            receiver.accept(*self.emit(2))
        for i in (1,2,3):
            receiver.accept(*self.emit(i))
            with self.assertRaises(ArithmeticError):
                receiver.accept(*self.emit(i))
        self.assertEqual(receiver.committed,3)

    def test_corruption(self):
        pkt,out,*_=self.emit(1)
        body=rpc.inspect_frame(pkt)
        invalid=rpc.seal(body[:-1]+bytes([2]))
        for wrong in (b"",pkt+b"x",pkt[:-1],pkt[:5]+b"z"+pkt[6:],invalid,rpc.seal(body[:19])):
            with self.assertRaises(ArithmeticError):
                rpc.read(wrong)
        receiver=rpc.Receiver()
        for k,value in [(0,pkt[:-1]),(1,out[:-1]),(1,self.emit(2)[1]),(4,bytes([1])*32),
                        (5,np.ones(385)),(6,dict(self.report,target=16.))]:
            row=list(self.emit(1))
            row[k]=value
            with self.assertRaises(ArithmeticError):
                receiver.accept(*row)
        self.assertEqual(receiver.committed,0)
        receiver.accept(*self.emit(1))

    def test_subtract_before_argmax_and_session_resets(self):
        graph=events.initial(self.rows)
        data=self.rows
        for anchor in (False,True,True):
            data,_=data.remove(anchor)
            graph=graph.remove(anchor)
            expected=events.initial(data)
            np.testing.assert_array_equal(graph.parts,expected.parts)
            np.testing.assert_array_equal(graph.sums,expected.sums)
            np.testing.assert_array_equal(graph.edges,expected.edges)
            episodes=np.split(data.raw,np.cumsum(data.lengths)[:-1])
            old=edge_map([{"features":q.astype(int)} for q in episodes[:sum(data.sessions[:data.anchors])]])
            self.assertEqual(old,events.edge_list(graph.edges))
