from unittest import TestCase
from . import draw as d

np=d.np


class Draw(TestCase):
    def test_zero_mass_and_path_only(self):
        _,paths,w=d.law()
        u=np.array([0,14,15,18,19])
        v=np.array([0,d.SCALE-1,0,d.SCALE-1,0])
        self.assertEqual(d.pick("low",w,u,v).tolist(),[0,1,6,9,6])
        self.assertEqual(d.pick("high",w,u,v).tolist(),[0,2,0,2,5])
        self.assertTrue((paths[d.pick("switch",w,u,v)]==[0,2]).all())

    def test_controlled_letters(self):
        tape=np.zeros((96,32),dtype=np.uint8)
        for i,n in enumerate([0,1,2,5,6,32]):
            tape[i,:n]=4
        local,peer,own=d.reports(tape)
        self.assertEqual(own[0,:6].tolist(),[0,1,2,2,3,3])
        self.assertEqual(local[0,5],0)
        self.assertTrue((local[1]==58904).all())
        self.assertTrue((peer[1]==19599).all())
        self.assertTrue(np.array_equal(peer,d.d.l.indices(own,4)))
