"""Oracle risk floor in the structural model logit=beta*s8 + unrestricted r(prefix)."""
from fractions import Fraction
import json
import math
from pathlib import Path


def truth(c):
    masses=[Fraction(1,2),Fraction(1,2)]
    for b in range(7,-1,-1):
        bit=(c>>b)&1
        w=[masses[z]*(Fraction(3,4) if z==bit else Fraction(1,4)) for z in (0,1)]
        masses=[(7*w[z]+w[1-z])/8 for z in (0,1)]
    return sum(masses),masses[1]/sum(masses)


def softplus(x):return max(x,0.)+math.log1p(math.exp(-abs(x)))
def sigmoid(x):return math.exp(-softplus(-x))
def loss(t,d):return softplus(d)-t*d


def calculate():
    data=[truth(i) for i in range(256)];assert sum(w for w,t in data)==1
    bayes=math.fsum(float(w)*loss(float(t),math.log(float(t))-math.log1p(-float(t))) for w,t in data)
    result=[]
    for c in range(33):
        beta=max(0.,math.log((c+1)/(33-c)));a=math.exp(beta)
        risks=[];anchor=[];maximum=0.
        for h in range(128):
            (w0,t0),(w1,t1)=data[2*h:2*h+2]
            pi=float(w1/(w0+w1));mu=float((w0*t0+w1*t1)/(w0+w1))
            A=a*(1-mu); B=pi*a*a+(1-pi)-mu*(1+a*a); disc=math.sqrt(B*B+4*A*mu*a)
            u=(2*mu*a/(disc+B) if B>=0 else (disc-B)/(2*A));r=math.log(u)
            maximum=max(maximum,abs(pi*sigmoid(r+beta)+(1-pi)*sigmoid(r-beta)-mu))
            risks.extend((float(w0)*loss(float(t0),r-beta),float(w1)*loss(float(t1),r+beta)))
            anchor.extend((float(w0)*loss(float(t0),-beta),float(w1)*loss(float(t1),beta)))
        best=math.fsum(risks);base=math.fsum(anchor)
        assert bayes<=best+2e-14 and best<=base+2e-14 and maximum<2e-14
        result.append({"matches":c,"beta":beta,"shared_anchor_nll":base,"unrestricted_prefix_floor":best,
                       "structural_excess_over_bayes":best-bayes,"maximum_achievable_gain":base-best,"max_stationarity_error":maximum})
    return {"bayes_nll":bayes,"table":result,"oracle_rows":256,"prefix_roots":33*128,"dataset_draws":0,"model_imports":0,"training":0,
            "scope":"Conditional mathematical benchmark supplied the true data law and an independent free intercept for every prefix; no trained model can claim this information."}


if __name__=="__main__":print(json.dumps(calculate(),indent=2))
