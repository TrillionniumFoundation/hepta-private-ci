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

    def exercise(self,seq,theta,lost=None):
        m=self.model
        tags=np.asarray(seq+[3]*(32-len(seq))+[2]*32,dtype=np.uint8).reshape(64,1)
        valid=np.ones_like(tags)
        if lost is not None:
            valid[lost]=0
        opts=d.config(RULE*7,4,RULE*3,theta,m.k)
        path,act=d.baseline.apply(m,opts,np.zeros(tags.shape,dtype=np.uint16),tags,valid)
        if lost is None:
            codes=(3-tags[:,0]).tolist()
            off,on=[d.baseline.reference(m,settings,codes) for settings in
                    (d.baseline.config(RULE*7,4),d.baseline.config(RULE*7,4,"retired",RULE*3))]
            expected=d.combine(off,on,d.admission(m,off,codes),theta)
            self.assertTrue(np.array_equal(path[:,0],expected))
            self.assertTrue(np.array_equal(act[:,0],np.where(expected==2,2,0)))
        else:
            self.assertTrue((path[lost+1:]==0).all() and (act[lost:]==0).all())
        return int(path[32,0])

    def test_steps(self):
        for theta in range(-3,2):
            self.assertEqual(self.exercise([1],theta),int(theta>=-2))
            self.assertEqual(self.exercise([3]*5+[1],theta),int(theta>=-2))
            self.assertEqual(self.exercise([3]*7,theta),int(theta>=0))
            for rejected in ([2,1],[2,3,1],[2,2]+[1]*30):
                self.assertEqual(self.exercise(rejected,theta),0)

    def test_fail_closed(self):
        for tick in (0,32,33,34,35):
            self.exercise([1],-2,tick)

    def test_packet(self):
        old=d.baseline.config(RULE*7,4)
        for limit in (-1605,535):
            opts=d.config(RULE*7,4,RULE*3,limit)
            self.assertEqual(len(opts)-len(old),26)
            self.assertEqual(int.from_bytes(opts[-2:],"little",signed=True),limit)
        for limit in (-1606,536,True):
            with self.assertRaises(ArithmeticError):
                d.config(RULE*7,4,RULE*3,limit)
