"""Two physical F32 writes in the upper window. No edits of the financial graph."""
from fractions import Fraction as F
import numpy as np, mpmath as mp, math
from clock_draw import save,sha
from window_open import mount,FILES
def need(v,s):
    if not v:raise ValueError(s)
def exact(v):return F.from_float(float(v))
def real(v):
    q=exact(v)
    return mp.mpf(q.numerator)/q.denominator
def whole(par):
    x,a,mu,s,h,T=map(real,par)
    need(mu>0 and a>0 and x>0 and s>0,'finite regime')
    p=2*mu/s**2
    return mp.exp(-p*x)/(-mp.expm1(-p*a))
def fv(b):return float(np.array(b,'<u4').view('<f4'))
def uv(x):return int(np.array(x,'<f4').view('<u4'))
def bounds(z):
    b=exact(z['outputs']['m']);e=exact(z['absolute_error_upper']['m'])
    return b-e,b+e
def upper(q):return math.nextafter(float(q),math.inf)
def gap(a,b):return upper(max(abs(a[0]-b[1]),abs(a[1]-b[0])))
def scaled_error(par,old,ratio):
    # Interval evaluation uses exact stored input floats, not decimal string approximations.
    def total(a):
        x,r,m,s,_,_=map(lambda f:mp.iv.mpf(float(f)),a)
        k=2*m/s**2
        return mp.iv.exp(-k*x)/(1-mp.iv.exp(-k*r))
    upper=(abs(total(par)/total(old)*100-ratio)/100).b
    rounded=float(upper)
    if not mp.iv.mpf(rounded)>=upper:
        rounded=math.nextafter(rounded,math.inf)
    need(math.isfinite(rounded) and mp.iv.mpf(rounded)>=upper,'upper conversion')
    return rounded
def attempt(M,u,ratio,final=1.2):
    need(type(ratio)is int and 0<ratio<500,'integer percent')
    net=M.WindowNetwork()
    phi=M.baseline()
    original=phi.tobytes()
    base=net.forward(phi,u,final)
    old=base['contexts'][1]['parameters']
    goal=bounds(base['contexts'][1]['renewal'])
    t=whole(old)*ratio/100
    x,a,mu,s,h,T=map(real,old)
    k=2*mu/s**2
    p0=mp.exp(-k*x)
    rec=dict(input=u,ratio=ratio,context=old.tolist(),baseline=base['prediction'].tolist(),
        intrinsic_before=float(whole(old)),target=float(t),counts=net.budget.counts)
    def reject(msg):
        need(phi.tobytes()==original,'mutated')
        rec['status']=msg
        return rec
    if t<=p0:return reject('below-first')
    proposed=-mp.log1p(-p0/t)/k
    rec['ideal_reset']=float(proposed)
    if not mp.mpf('.5')<=proposed<=mp.mpf('1.25'):return reject('reset-box')
    val=old.copy()
    tests=[]
    r=uv(float(proposed))
    for bits in (r-1,r,r+1):
        if not .5<=fv(bits)<=1.25:continue
        val[1]=fv(bits)
        tests.append((abs(whole(val)-t),bits))
    val[1]=fv(min(tests)[1])
    rec['reset']=float(val[1])
    rec['lifetime_ratio_error_upper']=scaled_error(val,old,ratio)
    if rec['lifetime_ratio_error_upper']>1e-7:return reject('ratio')
    samples=[]
    def point(i):
        val[4]=fv(i)
        z=net.oracle_point(val.copy(),kind='edit')
        lo,hi=bounds(z)
        side=1 if lo>goal[1]else (-1 if hi<goal[0]else 0)
        samples.append((gap((lo,hi),goal),i,side,z['outputs']['m']))
        return side
    left,right=uv(.1),uv(.5)
    need(exact(fv(left))>=F(1,10),'lower endpoint')
    l,r=point(left),point(right)
    rec['endpoints']=[g[3]for g in samples]
    if l<0 or r>0:return reject('finite-box')
    if l*r!=0:
        while right-left>1:
            mid=(right+left)//2
            side=point(mid)
            if not side:break
            if side>0:left=mid
            else:right=mid
    err,best,_,_=min(samples)
    rec.update(hold=fv(best),finite_error_upper=err,queries=len(samples),
        bracketing=[fv(left),fv(right)])
    if err>1e-8:return reject('finite')
    updated=phi.copy()
    updated[1,7]=val[1];updated[1,9]=fv(best)
    out=net.forward(updated,u,final)
    z=out['contexts'][1]
    realp=z['parameters']
    need(np.array_equal(base['outputs'][0],out['outputs'][0]),'lower')
    need(np.array_equal(old[[0,2,3,5]],realp[[0,2,3,5]]),'channel')
    need(gap(bounds(z['renewal']),goal)==err and scaled_error(realp,old,ratio)<=1e-7,'full')
    rec.update(status='accepted',words=[uv(updated[1,j])for j in (7,9)],
        parent=sha(original),child=sha(updated.tobytes()),post=out['prediction'].tolist(),
        current_change=float(out['prediction'][1]-base['prediction'][1]),achieved=float(whole(realp)),
        actual_context=realp.tolist(),protected=True)
    updated[1,[7,9]]=phi[1,[7,9]]
    restored=net.forward(updated,u,final)
    need(updated.tobytes()==original and np.array_equal(restored['outputs'],base['outputs']),'undo')
    rec.update(restored=True)
    return rec
def run(d):
    M=mount(d,d/'src')
    mp.mp.dps=86
    rows=[]
    for u in (-.8,-.6,-.1,.2,.35,.8):
        for r in (50,90,95,98,102,105,110,200):
            q=attempt(M,u,r)
            rows.append(q)
        print(u,[v['status']for v in rows[-8:]],flush=True)
    save(d,'window_edit.json',dict(files=FILES,rows=rows))
