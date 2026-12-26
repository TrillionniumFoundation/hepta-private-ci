from types import SimpleNamespace
from unittest import TestCase

from . import device as x

d=x.d
np=x.np
KEYS=20825


def synthetic(dll):
    model=np.zeros(KEYS,dtype="<i2")
    model[:3]=(0,1,-2)
    model[-1]=2
    packet=model.tobytes()+bytes([0,1,2])*16+bytes([0,0,2])
    return SimpleNamespace(packet=packet,dll=dll,k=1)


class Device(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=x.compiled()
        cls.dll,_=cls.context.__enter__()
        cls.a=synthetic(cls.dll)
        assert cls.dll.validate(cls.a.packet,len(cls.a.packet),1)==0

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def test_validate(self):
        body=self.a.packet
        for test in (body[:-1],b"\xff\x03"+body[2:],body[:-2]+b"\x01\x02",body[:-1]+b"\x05"):
            self.assertNotEqual(self.dll.validate(test,len(test),1),0)
        for k in (-1,0,2,10001):
            self.assertNotEqual(self.dll.validate(body,len(body),k),0)
        with self.assertRaises(ArithmeticError):
            x.Adapter(self.dll,body)

    def test_causal(self):
        node=x.Node(self.a)
        self.assertEqual(node.request(0,0),0)
        node.reset(2)
        for j in range(15):
            self.assertEqual(node.request(2,j),1)
            self.assertEqual(node.receive(2,j,0,3,True),0)
        self.assertEqual(node.request(2,15),1)
        self.assertEqual(node.receive(2,15,19599,0,True),0)
        self.assertEqual(node.request(2,16),2)
        self.assertEqual(node.receive(2,16,0,3,True),2)
        self.assertEqual(node.request(2,17),2)
        self.assertEqual(node.receive(2,17),0)
        self.assertEqual(node.request(2,18),0)
        with self.assertRaises(ArithmeticError):
            node.reset(2)
        node.reset(3)
        self.assertEqual(node.request(3,0),1)
        self.assertEqual(node.receive(3,0,0,2,True),0)
        self.assertEqual(node.request(3,1),2)
        self.assertEqual(node.receive(3,1,2,3,True),2)

    def test_fallback(self):
        node=x.Node(self.a)
        cases=((0,0,19599,0,True),(1,1,19599,0,True),(1,0,19599,0,False),
               (1,0,-1,0,True),(1,0,19600,0,True),(1,0,19599,4,True),
               (1,0,(1<<32)+19599,0,True),(1<<64|1,0,19599,0,True))
        for item in cases:
            node=x.Node(self.a)
            node.reset(1)
            self.assertEqual(node.request(1,0),1)
            self.assertEqual(node.receive(*item),0)
            self.assertEqual(node.request(1,1),0)
        node.reset(2)
        self.assertEqual(node.request(2,0),1)
        self.assertEqual(node.request(2,0),0)
        self.assertEqual(node.receive(2,0,19599,0,True),0)
        self.assertEqual(node.request(2,1),0)
        node.reset(3)
        self.assertEqual(node.request(3,5),0)
        self.assertEqual(node.request(3,0),0)

    def test_batch(self):
        ranks=np.full((128,48),19599,dtype=np.uint16)
        tags=np.zeros(ranks.shape,dtype=np.uint8)
        valid=np.ones_like(tags)
        valid[1,:]=0
        requested,actions=x.Adapter.run(self.a,ranks,tags,valid)
        self.assertEqual(requested[:,0].tolist(),[1,2]+[0]*62+[1]+[2]*63)
        self.assertEqual(actions[:,0].tolist(),[0]*65+[2]*63)
        self.assertTrue((requested==requested[:,:1]).all() and (actions==actions[:,:1]).all())
