import unittest

import torch
from edit_solve import stats, solve, fit, matrices, objective, train, REG


class Tests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        torch.manual_seed(731)
        self.x=torch.randn((41,9),dtype=torch.float64)
        self.y=torch.arange(41)%7
        self.w=torch.randn((9,7),dtype=torch.float64)

    def test_gradient(self):
        d=torch.zeros_like(self.w,requires_grad=True)
        objective(self.x,self.y,self.w,d).backward()
        _,c=matrices(stats(self.x,self.y,self.w))
        self.assertLess(float((d.grad+c).abs().max()),1e-12)

    def test_rankdef(self):
        self.x[:,5:]=0
        s=[(x,y) for x,y in zip(self.x.split(11),self.y.split(11),strict=True)]
        d,info=fit(s,self.w)
        self.assertLess(float(d["closed"][5:].abs().max()),1e-12)
        self.assertLess(max(info["omission_error"]),1e-12)
        self.assertGreater(info["observed_decrease"],info["predicted_decrease"])

    def test_genuine_optimum_bound(self):
        a,c=matrices(stats(self.x,self.y,self.w))
        v=torch.randn_like(self.w)
        f=objective(self.x,self.y,self.w,v)
        f0=objective(self.x,self.y,self.w,torch.zeros_like(v))
        self.assertLess(f,f0-(c*v).sum()+.5*((a@v)*v).sum())

    def test_invalid(self):
        with self.assertRaises(ValueError):
            solve((0,0,0))
        with self.assertRaises(ValueError):
            train(self.x,self.y,self.w,"bad")
        with self.assertRaises(ValueError):
            stats(self.x,self.y[:-1],self.w)


if __name__=="__main__":
    unittest.main()
