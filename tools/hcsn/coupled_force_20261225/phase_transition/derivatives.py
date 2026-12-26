"""Closed financial derivatives for bounded deterministic phase analysis."""
import math
from pathlib import Path
import sys
import numpy as np
from scipy.special import ndtr
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"continuous_rate"))
from fields import FinancialForces


class ForceShape:
    def __init__(self, *, top=.8, kappa=.4, rho=.7):
        self.financial=FinancialForces(top)
        self.top,self.kappa,self.rho=top,kappa,rho

    def values(self,x):
        f=self.financial
        x=f._check(x)
        assert f.q==f.c
        cost=(1-f.tax)*f.c
        def source(p):
            h=lambda a:-np.expm1(-a*x)/a
            return f.delta*f.b*h(p-1)-cost*h(p)-(1-f.alpha*f.b)*f._integral(p,f.q,x)
        minus,plus=np.exp(-f.gamma*x)*source(-f.gamma),np.exp(f.eta*x)*source(f.eta)
        denominator=f.D*(f.eta+f.gamma)*f.b
        a=(minus-plus)/denominator
        ap=(-f.gamma*minus-f.eta*plus)/denominator
        root=math.sqrt(f.A*f.A+f.q/f.D)
        hit=sum(np.exp((w-f.A)*x)*ndtr(-x/f.sigma-w*f.sigma) for w in [root,-root])
        cash=f.delta*np.exp(x)-cost/f.b-(1/f.b-f.alpha)*hit
        app=(f.r*a-(f.r-f.delta-f.D)*ap-cash)/f.D
        pi=np.exp(-f.gamma*x)
        return (self.kappa*a+self.rho*pi,
                self.kappa*ap-self.rho*f.gamma*pi,
                self.kappa*app+self.rho*f.gamma*f.gamma*pi)

    def g(self,x):
        return self.values(x)[0]

    def slope(self,x):
        return self.values(x)[1]

    def curvature(self,x):
        return self.values(x)[2]
