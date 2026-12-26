from unittest import TestCase
from . import device as d
from ..student_teacher_likelihood.test_device import synthetic

np=d.np
RULE=[[4,0,-1,1]]


class Native(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=d.compiled()
        cls.model=synthetic(cls.context.__enter__()[0])

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def cases(self):
        yield 0,[1],2
        yield 1,[3,3,3,3,1],2
        yield 2,[2,1],2
        yield 3,[2,3,1],2
        for t in (1,5,6,13,14,21,22,29):
            yield 4+(2+t)//8,[2,2]+[1]*30,2*t
        yield -1,[2,2]+[1]*30,59

    def test_each_bit(self):
        for branch,seq,cap in self.cases():
            tags=np.asarray(seq+[3]*(32-len(seq))+[2]*32,dtype=np.uint8).reshape(64,1)
            for mask in (0,1,2,4,8,16,32,64,128,15,240,255):
                opts=d.config(RULE*7,cap,RULE,mask)
                expected,states=d.reference(self.model,RULE*7,cap,RULE,mask,(3-tags[:,0]).tolist())
                self.assertEqual(states.tolist(),[branch])
                path,actions=d.baseline.apply(self.model,opts,np.zeros_like(tags,dtype=np.uint16),tags,np.ones_like(tags))
                self.assertEqual(path[:,0].tolist(),expected.tolist())
                self.assertTrue((actions==np.where(path==2,2,0)).all())

    def test_lost(self):
        tags=np.asarray([1]*32+[2]*32,dtype=np.uint8).reshape(64,1)
        for j in (0,32,33,34,35,60):
            ready=np.ones_like(tags)
            ready[j]=0
            opts=d.config(RULE*7,4,RULE,1)
            path,actions=d.baseline.apply(self.model,opts,np.zeros_like(tags,dtype=np.uint16),tags,ready)
            self.assertTrue((path[j+1:]==0).all() and (actions[j:]==0).all())

    def test_bytes(self):
        only=len(d.config(RULE*7,4,RULE*3,0))
        for i in range(1,256):
            self.assertEqual(len(d.config(RULE*7,4,RULE*3,i))-only,24+int(i not in (15,255)))
        for i in (False,256,-1):
            with self.assertRaises(ArithmeticError):
                d.config(RULE*7,4,RULE*3,i)
