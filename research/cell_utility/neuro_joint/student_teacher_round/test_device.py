from unittest import TestCase
from . import device as d
from ..student_teacher_survey.test_device import mock


class Native(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=d.compiled()
        cls.dll,_=cls.context.__enter__()
        cls.packet=mock()

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def make(self,step,n,val):
        value=[0]*64
        value[7]=val
        body=d.p.struct.pack("<7H64h",0,100,200,300,400,500,2139,*value)
        return d.p.encode(step,n,64,2,[n*val-1,n*val],body)

    def test_extrema(self):
        for step,(_,length) in d.p.VERSIONS.items():
            for n in (length,4096):
                for side in (-1,1):
                    v=side*(4095 if step==1024 else 32767)
                    fields=d.old.observation([0,1]*n,[3]*2*n)
                    cfg=self.make(step,n,v)
                    self.assertEqual(d.old.apply(self.dll,self.packet,cfg,fields,64,1),(90,v*n))
                    self.assertTrue((d.terms(self.dll,self.packet,cfg,fields)==v).all())

    def test_refusal(self):
        cfg=self.make(1024,1649,1)
        fields=d.old.observation([0,1]*1649,[3]*3298)
        for altered in (cfg[:-1],cfg+b"0",bytes([11])+cfg[1:],bytes([9])+cfg[1:],
                        self.make(1024,1649,-4096),self.make(1024,1649,4096)):
            self.assertEqual(d.old.apply(self.dll,self.packet,altered,fields,64,2),(0,0))
        key=(1649,64,2)
        registry={key:cfg}
        for wire,worst,permission in ((cfg,3,True),(cfg,1,False),(self.make(1024,1649,0),1,True)):
            self.assertEqual(d.old.recommend(self.dll,self.packet,registry,key,wire,fields,worst,permission),(0,0))
        for idx,point in enumerate((0,32,19600,4,0,0)):
            rows=[v.copy() for v in fields]
            rows[idx][-1]=point
            self.assertEqual(d.old.apply(self.dll,self.packet,cfg,rows,64,2),(0,0))

    def test_drift(self):
        cfg=self.make(16384,1650,-32768)
        fields=d.old.observation([0,1]*1650,[3]*3300)
        self.assertEqual(d.old.apply(self.dll,self.packet,cfg,fields,64,2),(0,0))
        cfg=self.make(16384,1650,1)
        for k,drop,same in ((64,-1,1),(64,3,1),(64,0,0),(256,0,1)):
            self.assertEqual(d.old.apply(self.dll,self.packet,cfg,fields,k,drop,same),(0,0))
