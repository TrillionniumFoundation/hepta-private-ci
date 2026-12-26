from unittest import TestCase
from . import device as d
from ..student_teacher_survey.test_device import mock


class Ratio(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=d.compiled()
        cls.dll,_=cls.context.__enter__()
        cls.packet=mock()
        cls.cuts=[0,100,200,300,400,500,2139]
        cls.values=[0]*64
        cls.values[7]=4095
        cls.profile=d.struct.pack("<7H64h",*cls.cuts,*cls.values)

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def test_threshold(self):
        for n in (16,4096):
            controls=d.assemble(n,64,2,[(n-1)*4095,n*4095],self.profile)
            for j,tag in ((0,90),(1,75),(2,0)):
                ranks=[1,0]*j+[0,1]*(n-j)
                record=d.old.observation(ranks,[3]*len(ranks))
                got=d.old.apply(self.dll,self.packet,controls,record,64,2)
                self.assertEqual(got,(tag,(n-j)*4095))

    def test_negative(self):
        settings=[0]*64
        settings[7]=-3
        profile=d.struct.pack("<7H64h",*self.cuts,*settings)
        ctr=d.assemble(1653,4096,0,[-200,-100],profile)
        for j,tag in ((0,90),(33,90),(34,75),(66,75),(67,0)):
            fields=d.old.observation([0,1]*j+[1,0]*(1653-j),[3]*3306)
            self.assertEqual(d.old.apply(self.dll,self.packet,ctr,fields,4096,0),(tag,-3*j))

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
