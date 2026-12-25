"""Two controlled midpoint steps per scalar input, only one local price read."""
import os
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key]="1"
from fractions import Fraction as Q
import json
from pathlib import Path
import sys
import numpy as np

from implicit import tube as T
from implicit.certify import bern, grid
from implicit.cell import channels, step, R0
from graded.refine import decimal

N=1024
A,B,MU,NU=T.A,T.B,T.MU,T.NU
DT,EPS=2*A,2*B
RHO=1-NU
R=Q(".075")
K=Q(".01")
DLO,DHI=Q(".895"),Q("1.130")
LC,LR,MR=Q("1.032"),Q("1.443"),Q(".467")
CONTROL=R*(1/A+max(LC,LR/(1+B)))
HERE=Path(__file__).resolve().parent
BITS=(23,24,28,32,36,39,41,44)


def check_table():
    digest=T.certificate()['sha256']
    T.smooth()
    assert Q(0)<RHO<1 and NU==EPS/(1+B)
    for j,(_,risk,dc,dr) in enumerate(T.POLY):
        if grid(j)>Q(".1") or grid(j+1)<-Q(".1"):
            continue
        assert 0<min(bern(dc))<=max(bern(dc))<LC
        assert -LR<min(bern(dr))<=max(bern(dr))<-MR
        assert 0<min(bern(risk))<=max(bern(risk))<Q(".26")
        assert DLO<1+A*min(bern(dc))+MU*min(bern(dr))
        assert 1+A*max(bern(dc))+MU*max(bern(dr))<DHI
    assert CONTROL<Q(".441") and R<Q(".1")
    return digest


def envelope(bits):
    """Absolute radii. One arithmetic allowance and one storage rounding, each q."""
    assert bits>=23
    q=Q(1,2**(bits+1))
    # d has total perturbation q before encoding. Offset coefficients and final
    # drive each have another 2q of error. d-m(d) is 2-Lipschitz, not 1.
    w=q*(2/A+LC+LR/(1+B)+4)
    # Raw price and log conversion each have error 2q.
    e=Q("4.23")*q
    assert 2*q/(Q(".9")-2*q)+2*q<=e
    state=2*q
    # Midpoint perturbations z_i = a_i H + b_i, H = h-r0 at the pair start.
    kmin=2-MU*NU*LR
    assert kmin>DHI
    amin=MU/DHI
    amax=MU/DLO
    cmin=(kmin*amin+MU*RHO)/DHI
    cmax=(2*amax+MU*RHO)/DLO
    assert cmin>amax
    b1=(e+A*w)/DLO
    b2=(2*b1+e+A*w+(1+MU)*state)/DLO
    low=RHO**2-NU*LR*(RHO*amax+cmax)
    rate=RHO**2-NU*MR*(RHO*amin+cmin)
    assert Q(".953")<low<rate<Q(".968730")
    force=NU*LR*(RHO*b1+b2)+(RHO+1)*state
    slow=max(state,force/(1-rate))
    z1=amax*slow+b1
    z2=cmax*slow+b2
    # s_after - s_before - 2d = 2(z2-z1) - fast_err1 + fast_err2.
    # Retain the shared slow offset. No pair-index exponential.
    inc=2*((cmax-amin)*slow+b1+b2)+2*state
    fast=state+N*inc
    pre=R+fast
    mid=R+max(z1,z2)
    inter=R+fast+2*z1+state
    assert max(pre,inter)<Q(".092") and mid<Q(".076")
    assert R+q<Q(".076") and 2*N*q<R
    # Stored coefficient offsets, before adding or subtracting the price term.
    assert (R+q)*(2/A+LC+LR/(1+B))+2*q<1
    command=CONTROL+(fast+e)/A+w
    assert command<Q(".513")<Q(".55")
    # Stored states and reads all within signed unit range.
    assert Q(".1")/Q(".9")+2*q<1 and pre+e<1
    assert 0<T.R0-slow<T.R0+slow<Q(".26")
    assert Q(".26")+state<1 and RHO*(T.R0-slow)>state
    # Add 2q for the optional stored scalar division by DT.
    read=(fast+e)/DT+2*q
    assert (pre+e)/DT+2*q<1
    return dict(q=q,slow=slow,rate=rate,midpoint=mid,intermediate=inter,
                command=command,fast=fast,per_pair=inc,read=read,
                physical_charge=fast/DT+K*slow/EPS,
                input_cell_lower=2*N*q/DT)


def margin_check():
    # Import only the existing aggregate input/weight-grid witnesses.
    records=json.loads((HERE.parent/'onset'/'margin.json').read_text())
    rate=2**27
    err=Q(32,2*rate)
    out=[]
    for row in records:
        a,b=row['x_units'],row['w_units']
        assert Q(a,rate)+err<=5 and 2*a*b<2**63
        alpha=Q(*row['scale_ratio'])*Q(50,17)
        lo,hi=alpha-Q('1e-15'),alpha+Q('1e-15')
        assert lo>0 and DT*hi*5*(Q(b,rate)+err)<R
        gap=Q(row['grid_margin'],rate**2)-2*((a+b)*err/rate+err**2)
        budget=gap*lo/2
        assert budget>0
        bits=next(k for k in range(23,61) if envelope(k)['read']<budget)
        assert envelope(bits-1)['read']>=budget
        out.append(dict(task=row['task'],rows=row['rows'],fraction_bits=bits,
                        charge_budget_lower=decimal(budget,True,24),
                        read_upper=decimal(envelope(bits)['read'],places=24)))
    return out


def exact_storage(bits):
    # A finite reference implementation. All intermediates are rational; only
    # the named state, message, coefficient and command slots are quantized.
    from math import factorial
    assert 23<=bits<=44
    scale=1<<bits
    q=Q(1,2*scale)
    terms=16
    yy=Q(".12")
    assert Q(".1")**(terms+1)/(factorial(terms+1)*Q(".9"))<q
    assert yy**(terms+1)/((terms+1)*(1-yy))<q
    assert (Q(".076")/(2**(bits+5)))*(1/A+LC+LR/(1+B))<q
    assert Q(".4")/(2**(bits+5))*max(2,NU*LR)<q

    def store(x):
        i=round(x*scale)  # nearest with ties to even
        assert -scale<=i<scale
        return Q(i,scale)

    def sensor(s):
        assert abs(s)<Q(".1")
        y=store(sum(s**j/factorial(j) for j in range(1,terms+1)))
        assert abs(y)<yy
        return store(-sum((-y)**j/j for j in range(1,terms+1)))

    def bisect(fn,a,b):
        assert fn(a)<=0<=fn(b)
        for _ in range(bits+4):
            c=(a+b)/2
            if fn(c)<0:
                a=c
            else:
                b=c
        return (a+b)/2

    def controller(d,read):
        def eq(m):
            return (1+RHO)*T.R0-RHO*T.field(m)[1]-T.field(m+d)[1]
        m=bisect(eq,min(-d,Q(0)),max(-d,Q(0)))
        call,risk,*_=T.field(m)
        ell=(risk-T.R0)/(1+B)
        off1=store(m/A+call+ell)
        off2=store((d-m)/A+T.field(m+d)[0]-ell)
        return store(off1-read/A),store(off2+read/A)

    def plant(s,h,u):
        def eq(m):
            call,risk,*_=T.field(m)
            return m+A*call+MU*risk-s-MU*h-A*u
        m=bisect(eq,-Q(".2"),Q(".2"))
        return store(2*m-s),store(RHO*h+NU*T.field(m)[1])

    seq=[Q(x) for x in ("0",".075","-.075",".075",".042","-.031","0",".001","-.001")]
    s,h=Q(0),store(T.R0)
    peak=drive=Q(0)
    for a,b in zip(seq,seq[1:]):
        u,v=controller(store((b-a)/2),sensor(s))
        drive=max(drive,abs(u),abs(v))
        s,h=plant(s,h,u)
        s,h=plant(s,h,v)
        peak=max(peak,abs(s-b))
    err=abs(store(sensor(s)/DT)-seq[-1]/DT)
    bound=envelope(bits)
    assert peak<=bound['fast'] and err<=bound['read'] and drive<=bound['command']
    return dict(bits=bits,steps=len(seq)-1,final_read_error=decimal(err,places=24),
                peak_fast_error=decimal(peak,places=24),peak_command=decimal(drive))


def proof():
    digest=check_table()
    bounds=[]
    for bits in BITS:
        values={k:decimal(v,lower=(k=='input_cell_lower'),places=24)
                for k,v in envelope(bits).items()}
        bounds.append(dict(bits=bits,**values))
    return dict(table=digest,macro_steps=N,fast_radius=str(R),
                exact_drive_upper=decimal(CONTROL),storage=bounds,margins=margin_check(),
                rational_replay=[exact_storage(k) for k in (23,32,41,44)])


def storage(x,kind):
    x=np.asarray(x,dtype=float)
    assert np.max(abs(x))<1
    if kind=='float64':
        return x
    if kind=='float32':
        return x.astype(np.float32).astype(float)
    scale=2**kind
    code=np.rint(x*scale).astype(np.int64)
    assert code.min()>=-scale and code.max()<scale
    return code.astype(float)/scale


def offsets(d,kind):
    # Solve the scalar equation for all d. The sampled fast state never enters.
    x=storage(d,kind)
    rho=float(RHO)
    lo,hi=np.minimum(-x,0.),np.maximum(-x,0.)
    for _ in range(54):
        m=(lo+hi)*.5
        gap=rho*(channels(m)[1]-R0)+(channels(m+x)[1]-R0)
        lo,hi=np.where(gap>0,m,lo),np.where(gap>0,hi,m)
    m=.5*(lo+hi)
    a,b,*_=channels(m)
    c,g,*_=channels(m+x)
    assert np.max(abs(rho*(b-R0)+g-R0))<5.e-15
    ell=(b-R0)/(1+float(B))
    return storage(m/float(A)+a+ell,kind),storage((x-m)/float(A)+c-ell,kind)


def simulate(target,kind):
    def keep(a):
        return storage(a,kind)
    def observe(fast):
        return keep(np.log1p(keep(np.expm1(fast))))
    s,h=keep(np.zeros_like(target[0])),keep(np.full_like(target[0],R0))
    a,b=offsets(np.diff(target,axis=0)/2,kind)
    peak=dict(command=0.,fast=0.,slow=0.,intermediate=0.,physical_charge=0.,read=0.)
    def record(name,v):
        peak[name]=max(peak[name],float(np.max(abs(v))))
    for i in range(N):
        # Only one local quote. Both commands are fixed before the first step.
        known=observe(s)/float(A)
        u,v=keep(a[i]-known),keep(b[i]+known)
        record('command',np.stack([u,v]))
        s,h=map(keep,step(s,h,u,.45,1.))
        record('intermediate',s)
        s,h=map(keep,step(s,h,v,.45,1.))
        record('fast',s-target[i+1])
        record('slow',h-R0)
        record('physical_charge',(s-target[i+1])/.45-float(K/EPS)*(h-R0))
    err=keep(observe(s)/.45)-target[-1]/.45
    record('read',err)
    assert peak['command']<.55
    if kind=='float64':
        assert max(peak[k] for k in ('fast','slow','read','physical_charge'))<1e-9
    else:
        upper=envelope(24 if kind=='float32' else kind)
        for k,w in peak.items():
            assert w<float(upper[k])
    return dict(format=str(kind),**peak)


def replay():
    # 32 independent continuous prefix sequences plus four edge cases.
    rng=np.random.default_rng(24819)
    target=np.zeros((N+1,36))
    target[1:,:32]=rng.uniform(-.075,.075,(N,32))
    target[1:,32]=.075*(-1.)**np.arange(N)
    target[:,33]=np.linspace(0.,-.075,N+1)
    target[:,34]=np.arange(N+1)*2*.99*2**-25
    results=[simulate(target,k) for k in ('float64','float32',23,24,32,41)]
    assert results[3]['read']>=target[-1,34]/.45-1.e-12
    return dict(seed=24819,random_sequences=32,structured_sequences=4,
                macro_steps=N,measurements=results)


def verify(actual,saved):
    assert actual['proof']==saved['proof']
    for k in ('seed','random_sequences','structured_sequences','macro_steps'):
        assert actual['replay'][k]==saved['replay'][k]
    for r,s in zip(actual['replay']['measurements'],saved['replay']['measurements'],strict=True):
        assert r['format']==s['format']
        for k in r:
            if k!='format':
                assert abs(r[k]-s[k])<1e-10+1e-6*abs(r[k]),(k,r,s)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions are required')
    file=HERE/'pair.json'
    actual=dict(proof=proof(),replay=replay())
    if '--write' in sys.argv:
        file.write_text(json.dumps(actual,indent=2)+'\n')
    verify(actual,json.loads(file.read_text()))
    print(json.dumps(actual['proof']['margins']))
    print(json.dumps(actual['replay'],indent=2))
