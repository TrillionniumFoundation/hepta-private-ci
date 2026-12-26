from unittest import TestCase

from . import verify as v


class TestVectors(TestCase):
    def test_vector(self):
        c=v.c
        frame=c.packet(True,True,(15,15,15))
        inputs=list(v.rows([frame]))
        self.assertEqual(len(inputs),7)
        self.assertEqual(inputs[-1],(frame,6,1,[v.VECTOR]*4+[3*v.VECTOR]))
        self.assertEqual(max(inputs[-1][-1]),3*v.Q//4)

    def test_active(self):
        c=v.c
        frame=c.packet(True,False,(12,15))
        self.assertEqual([index for _,index,_,_ in v.rows([frame])],[0,1,3])
        self.assertEqual(c.reference(frame),bytes((1,1,3,0,3,0,0,0)))
