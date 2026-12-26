"""NumPy continuation-side financial fields for the fixed audited contract."""
import json
import math
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
from scipy.special import ndtr


class FinancialForces:
    def __init__(self, top):
        if not np.isfinite(top) or not 0 < top <= 4:
            raise ValueError("finite positive top at most four required")
        record=json.loads(Path(__file__).resolve().parents[1].joinpath("CURVES.json").read_text())
        self.top=float(top)
        self.contract=record["physical_contract"]
        p=self.contract
        self.b,self.q,self.c=p["boundary"],p["q"],p["coupon"]
        self.delta,self.alpha,self.tax=p["delta"],p["alpha"],p["tax"]
        self.sigma,self.r=p["financial_sigma"],p["r"]
        self.D=self.sigma**2/2
        self.A=(self.r-self.delta-self.D)/(self.sigma**2)
        self.Z=math.sqrt(self.A*self.A+self.r/self.D)
        self.eta,self.gamma=self.Z-self.A,self.Z+self.A
        primitive=solve_ivp(lambda x,y: [float(self.call(x))],(0,self.top),[0.],
            method="DOP853",rtol=2.5e-14,atol=2.5e-14,dense_output=True)
        if not primitive.success:
            raise ArithmeticError("equity primitive integration failed")
        self.primitive_solution=primitive

    def _check(self,x):
        x=np.asarray(x,dtype=float)
        if not np.isfinite(x).all() or np.any(x < 0) or np.any(x > self.top*(1+1e-14)):
            raise ValueError("distance outside declared finite continuum interval")
        return x

    def _integral(self,p,q,x):
        root=math.sqrt(self.A*self.A+q/self.D)
        c=p+self.A
        common=math.exp(self.r-q)*(ndtr(-c*self.sigma)-ndtr(-x/self.sigma-c*self.sigma))
        total=np.zeros_like(x)
        for w in [root,-root]:
            k=c-w
            if abs(k) < 1e-10:
                raise ValueError("this fixed-contract expression excludes singular denominator")
            total+=(ndtr(-w*self.sigma)-np.exp(-k*x)*ndtr(-x/self.sigma-w*self.sigma)-common)/k
        return total

    def call(self,x):
        x=self._check(x)
        gap=1-self.c/self.q
        disc=math.exp(-self.q)
        cost=(1-self.tax)*self.c+gap*(1-disc)
        def source(p):
            h=lambda a: -np.expm1(-a*x)/a
            return (self.delta*self.b*h(p-1)-cost*h(p)
                -gap*disc*self._integral(p,0.,x)
                -(self.c/self.q-self.alpha*self.b)*self._integral(p,self.q,x))
        equity=(np.exp(-self.gamma*x)*source(-self.gamma)-np.exp(self.eta*x)*source(self.eta))
        equity/=self.D*(self.eta+self.gamma)*self.b
        return np.where(x==0,0.,equity)

    def put(self,x):
        return np.exp(-self.gamma*self._check(x))

    def integrated_features(self,x):
        x=self._check(x)
        call_integral=self.primitive_solution.sol(x.ravel())[0].reshape(x.shape)
        put_integral=-np.expm1(-self.gamma*x)/self.gamma
        return np.stack((x,-call_integral,-put_integral),axis=-1)

    def features(self,x):
        x=self._check(x)
        return np.stack((np.ones_like(x),-self.call(x),-self.put(x)),axis=-1)

    def drift(self,x,parameters):
        return self.features(x)@np.asarray(parameters,dtype=float)
