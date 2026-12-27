import unittest
from test_reduced import public,fixed,dev
from reduced import F,optimize,plan
from future import witness,model,score,prior_set,pieces


class Future(unittest.TestCase):
    def test_extrema_against_dense_grid(self):
        p=public(.1)
        t=fixed(p,[1,3,5],lambda x:x[1]==x[2])
        _,_,y,_,_,_=optimize(p,t)
        best,worst,n=witness(p,t,y)
        self.assertGreater(best[0],0)
        self.assertLess(worst[0],0)
        sets=[]
        for j in (1,3,5,6):
            a=model(p,t,j)
            b=model(p,y,j)
            for u in (F(i,200) for i in range(201)):
                old=score(a,u)
                new=score(b,u)
                self.assertGreaterEqual(best[0],old[0]-new[0])
                self.assertLessEqual(worst[0],new[1]-old[1])

    def test_no_information_lost_if_only_retimed(self):
        p=dict(public(),read_delay=[2,1,1,1,1,1],read_price=[.12]+[.01]*5)
        t=fixed(p,[2],lambda x:x[0])
        _,_,y,_,_,_=optimize(p,t)
        best,worst,n=witness(p,t,y)
        self.assertEqual(best[0],0)
        self.assertAlmostEqual(float(worst[0]),.11*1.25)

    def test_clock_independent_policy(self):
        p=dev()
        arms,_=plan(p)
        x=arms['one'][0][1]
        y=arms['reduced'][0][1]
        best,worst,n=witness(p,x,y)
        self.assertGreater(best[0],0)
        for atom in (model(p,x,best[1]),model(p,y,worst[1])):
            for t in sorted(set(row[2] for row in atom)):
                pmf=pieces(atom,t)
                self.assertEqual(sum(a+t*b for loss,a,b in pmf),1)


if __name__=='__main__':
    unittest.main()
