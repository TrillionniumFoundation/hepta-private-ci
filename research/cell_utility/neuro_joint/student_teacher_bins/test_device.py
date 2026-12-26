from unittest import TestCase
from ..student_teacher_survey.test_device import mock
from . import device as d


class Receiver(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=d.compiled()
        cls.dll,_=cls.context.__enter__()
        cls.cfgs,cls.axes,cls.score=d.roster()
        cls.packet=mock()
        cls.cfg=cls.cfgs[16,4096,0]
        cls.obs=d.old.prior.observation([0]*32,[3]*32)

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def test_term(self):
        got=d.old.prior.apply(self.dll,self.packet,self.cfg,self.obs,4096,0)
        self.assertEqual(got,(0,16*self.score[0]))
        for i,j in enumerate((1,31,19600,4,0,0)):
            row=[a.copy() for a in self.obs]
            row[i][0]=j
            self.assertEqual(d.old.prior.apply(self.dll,self.packet,self.cfg,row,4096,0),(0,0))

    def test_padding(self):
        for i,mask in ((0,16),(24,128),(165,128)):
            damaged=bytearray(self.cfg)
            damaged[i]^=mask
            self.assertEqual(d.old.prior.apply(self.dll,self.packet,bytes(damaged),self.obs,4096,0),(0,0))

    def test_same_bucket(self):
        fields=[[x.copy() for x in self.obs] for _ in range(48)]
        self.assertTrue(d.consistent(fields,16))
        fields[-1][2][-1]=1
        self.assertFalse(d.consistent(fields,16))
        self.assertFalse(d.consistent(fields[:-1],16))
