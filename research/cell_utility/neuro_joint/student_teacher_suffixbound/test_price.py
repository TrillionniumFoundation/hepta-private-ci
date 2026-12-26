from unittest import TestCase
from . import price as p


class Pricing(TestCase):
    def test_adjust(self):
        fit=p.s.read("fit")
        model=p.s.seed()
        for k in (16,64,128):
            coeff,active=p.coefficients(k,fit)
            self.assertTrue(max(active)<=k)
            self.assertTrue(all(0<x<=1 for x in coeff))
        for k,data in fit["results"].items():
            proof=data["decision"]
            n=proof["first"]
            limits=proof["rows"][str(n)]
            gamma=tuple(p.Q(z["consistent"],p.s.S) for z in data["bounds"])
            x=p.means(model,75)
            y=p.means(model,95)
            self.assertEqual(p.threshold(n,x[0],gamma[0]),limits[0])
            self.assertEqual(p.interval(n,limits[0],x,gamma)[1]*p.v.R,limits[1])
            self.assertEqual((1-p.interval(n,limits[0],y,gamma)[0])*p.v.R,limits[2])
