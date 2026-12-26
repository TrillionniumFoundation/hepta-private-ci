from unittest import TestCase
from .stream import *
from ..peer import advance


class Stream(TestCase):
    def test_project(self):
        for t,n in enumerate(STOPS):
            for a in (0,1,n//2,n):
                for c in (0,n-a):
                    rows=[[a,n-a-c,c,n-a,n-1]]+[None]*4
                    self.assertEqual(unpack(body(rows,True),t,True),rows)
                    reduced=unpack(body(rows,False),t,False)
                    self.assertEqual(reduced[0][:3],rows[0][:3])
                    self.assertEqual(advance(rows[:1],[0,0]),advance(reduced[:1],[0,0]))
        for bad in (b"",bytes([32]),bytes([1]),bytes([0,0]),bytes([1,255,255,255,255])):
            self.assertRaises(ValueError,unpack,bad,0,False)

    def test_sequence(self):
        packets=[]
        for i in ALL:
            reply,prior=step(request(0,i,seed="cb"*32),i,0,None)
            packets.append(reply)
        req=request(1,i,packets)
        for b in (decode(req)[:-1],decode(req)+b"a",bytes([1,1,i,1])+decode(req)[4:]):
            self.assertRaises(ValueError,step,encode(b),i,1,prior)
        self.assertRaises(ValueError,step,req,i,2,prior)
        self.assertRaises(ValueError,step,req,0,1,prior)
        self.assertRaises(ValueError,request,1,i,packets[::-1])
        self.assertRaises(ValueError,step,req+"\n",i,1,prior)
        self.assertEqual(len(step(req,i,1,prior)[1][3]),1)

    def test_states(self):
        for digit in range(3):
            s=[[[digit-1]*2]*6]*5
            self.assertEqual(int.from_bytes(state_bytes(s),"little"),digit*(3**60-1)//2)
