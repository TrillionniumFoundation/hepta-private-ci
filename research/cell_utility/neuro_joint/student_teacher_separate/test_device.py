from unittest import TestCase
from . import device as d
from ..student_teacher_survey.test_device import mock


class Joint(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=d.compiled()
        cls.dll,_=cls.context.__enter__()
        cls.packet=mock()
        cls.cuts=[0,100,200,300,400,500,2139]
        cls.values=[0]*64
        cls.values[7]=65535
        cls.profile=d.struct.pack("<71H",*cls.cuts,*cls.values)

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def test_threshold(self):
        for n in (16,4096):
            controls=d.assemble(n,64,2,[(n-1)*65535,n*65535],self.profile)
            for j,tag in ((0,90),(1,75),(2,0)):
                ranks=[1,0]*j+[0,1]*(n-j)
                record=d.old.observation(ranks,[3]*len(ranks))
                got=d.old.apply(self.dll,self.packet,controls,record,64,2)
                self.assertEqual(got,(tag,(n-j)*65535))

    def test_errors(self):
        cfg=d.assemble(16,64,2,[1,2],self.profile)
        for k in range(6):
            data=d.old.observation([0,1]*16,[3]*32)
            data[k][0]=[1,33,19600,4,0,0][k]
            self.assertEqual(d.old.apply(self.dll,self.packet,cfg,data,64,0),(0,0))
        data=d.old.observation([0,1]*16,[3]*32)
        for bad in (cfg[:-1],cfg+b"0",cfg[:24]+b"\x01"+cfg[25:],bytes([6])+cfg[1:]):
            self.assertEqual(d.old.apply(self.dll,self.packet,bad,data,64,0),(0,0))
        self.assertEqual(d.old.apply(self.dll,self.packet,cfg,data,64,5),(0,0))
