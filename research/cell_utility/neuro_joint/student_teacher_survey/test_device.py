from unittest import TestCase
from . import device as d


def mock():
    word=d.np.zeros(20825,dtype="<i2")
    word[0]=-1070
    word[1]=1070
    policy=(bytes(535)+b"\x01"+b"\x02"*535)*16+bytes(536)+b"\x02"*535
    return word.tobytes()+policy


class Historical(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stream=d.compiled()
        cls.dll=cls.stream.__enter__()[0]
        cls.packet=mock()
        cls.cfg=d.encode("positive",16,64,0,[11,14],b"")
        cls.good=d.observation([0,1]*16,[3,3]*16)

    @classmethod
    def tearDownClass(cls):
        cls.stream.__exit__(None,None,None)

    def test_slots(self):
        for i in range(17):
            fields=d.observation([0,1]*i+[1,0]*(16-i),[3]*32)
            expected=90 if i>=14 else 75 if i>=11 else 0
            self.assertEqual(d.apply(self.dll,self.packet,self.cfg,fields,64,0),(expected,i))

    def test_closed(self):
        for index,bad in enumerate((1,31,19600,4,0,0)):
            info=[v.copy() for v in self.good]
            info[index][6]=bad
            self.assertEqual(d.apply(self.dll,self.packet,self.cfg,info,64,0),(0,0))
        for k,drift,ok in ((64,-1,1),(64,1,1),(64,0,0),(256,0,1)):
            self.assertEqual(d.apply(self.dll,self.packet,self.cfg,self.good,k,drift,ok),(0,0))
        for broken in (self.cfg[:-1],self.cfg+b"0",bytes([6])+self.cfg[1:]):
            self.assertEqual(d.apply(self.dll,self.packet,broken,self.good,64,0),(0,0))

    def test_wide(self):
        raw=bytes(268)+d.struct.pack("<6H",65535,0,0,0,2140,65535)
        hits=4096*65535**2
        cfg=d.encode("calibrated",4096,256,5,[hits-1,hits],raw)
        rows=d.observation([0,1]*4096,[3]*8192)
        self.assertEqual(d.apply(self.dll,self.packet,cfg,rows,256,5),(90,hits))
        raw=bytes(268)+d.struct.pack("<6H",65535,65534,0,0,2140,65535)
        cfg=d.encode("calibrated",4096,256,5,[1,2],raw)
        rows=d.observation([0]*8192,[3]*8192)
        self.assertEqual(d.apply(self.dll,self.packet,cfg,rows,256,2),(0,-4096*65535*65534))

    def test_installation(self):
        settings=(16,64,0)
        m={settings:self.cfg}
        for cfg,rows,shift,valid in ((self.cfg,self.good,1,True),(self.cfg,b"",0,True),
                                      (self.cfg[:-1]+b"\x01",self.good,0,True),(self.cfg,self.good,0,False)):
            result=d.recommend(self.dll,self.packet,m,settings,cfg,rows,shift,valid)
            self.assertEqual(result,(0,0))
        self.assertEqual(d.recommend(self.dll,self.packet,m,settings,self.cfg,self.good,0,True),(90,16))
