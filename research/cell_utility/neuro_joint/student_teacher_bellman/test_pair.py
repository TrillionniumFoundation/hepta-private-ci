from unittest import TestCase
from . import pair as a


class Two(TestCase):
    def test_endpoints(self):
        x=a.np.array([68,25],dtype=a.np.uint64)
        y=a.np.array([16,97],dtype=a.np.uint64)
        self.assertEqual(a.mix((x,y),75,75).tolist(),[68,79])
        self.assertEqual(a.mix((x,y),95,95).tolist(),[18,97])

    def test_moves(self):
        row=a.a.start(4)
        kernel=a.a.kernel([-1,1],[[1,0]]*8+[[0,1]]*4)
        with a.compiled() as (step,_):
            x,y=step(False,kernel,row)
            self.assertEqual(x.tolist(),[0]+row.tolist()[:-1])
            self.assertEqual(y.tolist(),row.tolist()[1:]+[a.S])
            for side in (75,95):
                weighted=a.two(step,kernel,row,side)
                base=a.mix(step(False,kernel,a.mix((x,y),side,side)),side,side)
                self.assertTrue((weighted>=base).all())

    def test_upper(self):
        row=a.np.zeros(7,dtype=a.np.uint64)
        kernel=a.a.kernel([-1,1],[[1,0]]*8+[[0,1]]*4)
        with a.compiled() as (step,_):
            x,y=step(True,kernel,row)
            self.assertEqual(x.tolist(),[a.S]+[0]*6)
            self.assertEqual(y.tolist(),[0]*6+[a.S])
