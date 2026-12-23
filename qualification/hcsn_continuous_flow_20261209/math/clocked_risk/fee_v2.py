"""Static fee perturbation, order of contact and an anchor restoring regularity."""
from pathlib import Path
from hashlib import sha256
import json,time,sys,traceback
import mpmath as mp
import numpy as np
from .amplitude import Tuned
here=Path(__file__).resolve().parent


def trial(profile,weight):
    m=profile['order']
    p=Tuned(order=m,lam=profile['lam'])
    p.chosen=profile['chosen']
    b0=mp.mpf('-.05')
    x=mp.mpf('.20')
    D,r,L,a,d,eps,lam,w=map(mp.mpf,[p.D,p.r,p.L,p.a,p.d,p.eps,p.lam,weight])
    k=mp.sqrt(r/D)
    eta=mp.exp(-r*d)
    Z=L-b0
    def phi(y):return mp.cosh(k*(L-y))
    def phiprime(y):return -k*mp.sinh(k*(L-y))
    def A(y):return (y+mp.sinh(k*((L+b0)/2-y))/(k*mp.cosh(.5*k*Z)))/r
    def Ax(y):return (1-mp.cosh(k*((L+b0)/2-y))/mp.cosh(.5*k*Z))/r
    def G(y):
        u=y-b0
        def I(j):return u**(j+1)*mp.hyp1f1(j+1,j+2,-lam*u)/(j+1)
        return Z*I(m)-I(m+1)
    NA=A(a)-A(b0)
    N=G(a)
    def W(y):return 1-eps*G(y)/N-w*(A(y)-A(b0))/NA
    def Wx(y):return -eps*(y-b0)**m*(L-y)*mp.exp(-lam*(y-b0))/N-w*Ax(y)/NA
    def shift(b):return -Wx(b)/phiprime(b)
    def fee(b):return W(b)-eta*W(a)+shift(b)*(phi(b)-eta*phi(a))
    initial=fee(b0)
    order=1 if w else m
    D0=phi(b0)-eta*phi(a)
    curvature=mp.tanh(k*Z/2)/(D*k*NA)
    gamma=((eps*Z/N if m==order else 0)+w*curvature)/(-phiprime(b0))
    coeff=gamma*D0
    grad=phi(x)/D0
    tests=[]
    for exponent in (8,14,20,26,32):
        for sign in (-1,1):
            delta=sign*mp.mpf(10)**(-exponent)
            leading=-sign*(abs(delta)/coeff)**(mp.mpf(1)/order)
            f=lambda t:(fee(b0+t*leading)-initial)/delta-1
            scale=mp.findroot(f,(mp.mpf('.94'),mp.mpf('1.06')),tol=mp.mpf('1e-44'))
            s=scale*leading
            b=b0+s
            adj=shift(b)
            smooth=abs(Wx(b)+adj*phiprime(b))
            gap=abs((fee(b)-initial)/delta-1)
            slope=adj*phi(x)/delta
            local=phi(x)/(phi(b)-eta*phi(a))
            asym=abs(scale-1)
            value_error=abs(slope/grad-1)
            inverse=s/delta
            numerical=None
            if exponent==8:
                current=float(b)
                old=float(b0)
                z=np.linspace(current,p.L,801)
                z0=np.linspace(current-2.,current,801)
                target=float(W(b)+adj*phi(b))
                g=p.primitive(old,z)[0]
                norm=p.primitive(old,p.a)[0]
                f=p.original(old,z)-p.original(old,old)
                base=p.original(old,p.a)-p.original(old,old)
                cont=1-p.eps*g/norm-weight*f/base+float(adj)*np.cosh(p.k*(p.L-z))
                _,_,_,running=p.evaluate(old,z0,0.)
                flow=running[:,1]-weight*running[:,0]
                numerical=[float((target-cont).min()),float((flow-p.r*target).min())]
            tests.append(dict(delta=float(delta),displacement=float(s),inverse=float(inverse),
                relative_wall_error=float(asym),relative_fee_error=float(gap),
                smooth_error=float(smooth),value_secant=float(slope),value_derivative=float(local),
                relative_value_error=float(value_error),sampled_minimum_slacks=numerical,
                passed=bool(gap<mp.mpf('1e-30') and smooth<mp.mpf('1e-40') and
                     (not numerical or min(numerical)>-1e-8) and
                     (exponent!=32 or max(asym,value_error)<mp.mpf('1e-4')))))
    return dict(order=m,weight=weight,leading_power=order,coefficient=float(coeff),fee=float(initial),
               value_slope=float(grad),tests=tests,passed=all(q['passed'] for q in tests))


def run():
    pin=here/'FEE_V2_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if sha256((here.parent/f).read_bytes()).hexdigest()!=h:raise ValueError(f)
    prior=json.loads((here/'AMPLITUDE_RESULT.json').read_text())
    mp.mp.dps=80
    rows=[trial(q,w) for q in prior['profiles'] for w in [0.,.1]]
    return dict(manifest=sha256(pin.read_bytes()).hexdigest(),precision=mp.mp.dps,rows=rows,
             passed=all(q['passed'] for q in rows))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'FEE_V2_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc(limit=5))
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

