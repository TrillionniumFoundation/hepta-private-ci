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

    def exercise(self,seq,theta,lost=None,slope=0):
        m=self.model
        tags=np.asarray(seq+[3]*(32-len(seq))+[2]*32,dtype=np.uint8).reshape(64,1)
        valid=np.ones_like(tags)
        if lost is not None:
            valid[lost]=0
        opts=d.config(RULE*7,4,RULE*3,theta,slope,m.k)
        path,act=d.baseline.apply(m,opts,np.zeros(tags.shape,dtype=np.uint16),tags,valid)
        if lost is None:
            codes=(3-tags[:,0]).tolist()
            off,on=[d.baseline.reference(m,settings,codes) for settings in
                    (d.baseline.config(RULE*7,4),d.baseline.config(RULE*7,4,"retired",RULE*3))]
            expected=d.combine(off,on,d.admission(m,off,codes),theta,slope)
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

    def test_clock(self):
        for theta in range(-3,2):
            for slope in range(-8,8):
                for t in range(1,8):
                    result=self.exercise([3]*(t-1)+[1],theta,slope=slope)
                    self.assertEqual(result,int(-2<=theta+slope*(t-4)))
                self.assertEqual(self.exercise([3]*7,theta,slope=slope),int(0<=theta+3*slope))
                for rejected in ([2,1],[2,3,1],[2,2]+[1]*30):
                    self.assertEqual(self.exercise(rejected,theta,slope=slope),0)

    def test_malformed(self):
        m=self.model
        shape=(64,1)
        tags=np.full(shape,3,dtype=np.uint8)
        a=d.config(RULE*7,4,RULE*3,-1,7,m.k)
        for opts in (a[:-2]+b"\xff\xff",a[:-2]+d.g.pack(2,0),a[:-1],a+b"\0",bytes([4])+a[1:]):
            with self.assertRaises(ArithmeticError):
                d.baseline.apply(m,opts,np.zeros(shape,dtype=np.uint16),tags,np.ones_like(tags))

    def test_fail_closed(self):
        for tick in (0,32,33,34,35):
            self.exercise([1],-2,tick)

    def test_packet(self):
        old=d.baseline.config(RULE*7,4)
        for limit in (-1605,535):
            opts=d.config(RULE*7,4,RULE*3,limit,-8)
            self.assertEqual(len(opts)-len(old),26)
            self.assertEqual(d.g.unpack(opts[-2:]),(limit,-8))
        for limit in (-1606,536,True):
            with self.assertRaises(ArithmeticError):
                d.config(RULE*7,4,RULE*3,limit,-8)
