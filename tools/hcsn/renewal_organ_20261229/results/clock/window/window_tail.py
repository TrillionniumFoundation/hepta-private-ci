"""Causal editing at a stopping event. Unchanged prefix up to a common horizon."""
from window_open import mount
from window_edit import whole,real,fv,uv,bounds,need
from clock_draw import sha,save
import mpmath as mp,json,numpy as np,math,struct
from scipy.special import ndtr
C=3.0
FINAL=4.5
def prob(d,T,mu,s):
    t=np.maximum(T,1e-100)
    denom=s*np.sqrt(t)
    y=ndtr(-(d+mu*t)/denom)+np.exp(-2*mu*d/(s*s))*ndtr(-(d-mu*t)/denom)
    return np.where(T>0,y,0.)
def density(d,T,mu,s):
    t=np.maximum(T,1e-100)
    return np.where(T>0,d*np.exp(-(d+mu*t)**2/(2*s*s*t))/(s*t*np.sqrt(2*np.pi*t)),0.)
def renewal(par,t,pdf):
    x,a,m,s,h,_=par
    op=density if pdf else prob
    return sum(op(x+j*a,t-j*h,m,s) for j in range(24))
def rule(n):
    z,w=np.polynomial.legendre.leggauss(n)
    return .5*(z+1),.5*w
def grid(lo,hi,h,rule):
    z,w=rule
    # Split at hold boundaries counted back from the upper limit.
    points=np.array(sorted(set([lo]+[hi-i*h for i in range(25)if hi-i*h>lo])))
    step=np.diff(points)[:,None]
    return (points[:-1,None]+step*z).ravel(),(step*w).ravel()
def effect(par,b,r):
    x,a,m,s,h,T=par
    v,w=grid(C,FINAL,h,r)
    prev=renewal(par,v,True)
    # Compare two first-restart laws, then use the edited reset for continuation.
    diff=sum(prob(j*b,FINAL-v-j*h,m,s)-prob(a+(j-1)*b,FINAL-v-j*h,m,s)
          for j in range(1,9))
    return float((w*prev)@diff)
def alternate(par,b,r):
    x,a,m,s,h,T=par
    v,w=grid(C,FINAL,h,r)
    y,wy=grid(0.,C,h,r)
    # Source flux of the first event strictly after C, via all possible prior prefixes.
    g=density(x,v,m,s)+density(a,v[:,None]-y[None,:]-h,m,s)@(wy*renewal(par,y,True))
    series=lambda d:sum(prob(j*d,FINAL-v-j*h,m,s)for j in range(1,9))
    full=renewal(par,C,False)+float((w*g)@(1+series(b)))
    return float(full-renewal(par,FINAL,False)),float(abs((w*g)@(1+series(a))+renewal(par,C,False)-renewal(par,FINAL,False)))
def model(a,b):
    # Header, threshold time as binary64, original binary64 reset and edited F32 reset.
    return struct.pack('<4sddf',b'WR01',C,a,0. if b==a else b)
def restart(t,packet):
    version,start,a,b=struct.unpack('<4sddf',packet)
    need(version==b'WR01' and start==C and a==.85 and (b==0 or .5<=b<=1.25) and math.isfinite(t)and t>=0,'header')
    return b if b and t>start else a
def solve(M,row,low,high,independent):
    # Freeze the second window's actual channels before extending its clock.
    net=M.WindowNetwork()
    par=net.forward(M.baseline(),row['u'],row['T'])['contexts'][1]['parameters']
    x,a,m,s,h,t=map(float,par)
    need(.1<h<.5 and h==.2 and m>0 and 0<t<=C and a==.85,'regime')
    old=par.copy();old[5]=C
    obs=net.oracle_point(old,kind='edit')
    lo,hi=bounds(obs)
    iv=mp.iv
    B=whole(par);k=2*real(m)/real(s)**2;P=mp.exp(-k*real(a))
    M0=real(obs['outputs']['m'])
    target=B*row['request']/100
    first=(B-M0)*(1-P)
    need(target>M0+first,'unattainable')
    ideal=-mp.log1p(-first/(target-M0))/k
    need(mp.mpf('.5')<=ideal<=mp.mpf('1.25'),'outside')
    bit=uv(float(ideal))
    def err(i):
        return abs(M0+first/(1-mp.exp(-k*real(fv(i))))-target)
    b=fv(min((err(i),i) for i in (bit-1,bit,bit+1)if .5<=fv(i)<=1.25)[1])
    rational=lambda q:iv.mpf(q.numerator)/q.denominator
    mc=iv.mpf([rational(lo).a,rational(hi).b])
    K=2*iv.mpf(m)/iv.mpf(s)**2
    stay=1-iv.exp(-K*a)
    base=iv.exp(-K*x)/stay
    post=mc+(base-mc)*stay/(1-iv.exp(-K*b))
    e=abs(post/base-iv.mpf(row['request'])/100).b
    bound=math.nextafter(float(e),math.inf)
    need(iv.mpf(bound)>=e and bound<=1e-7,'field')
    before=model(a,a)
    # Disabled state bypasses edited slot, which cannot generally store the binary64 parent.
    after=model(a,b)
    need(len(after)==24 and after[:20]==before[:20],'layout')
    for u in (0.,t,math.nextafter(C,-math.inf),C,math.nextafter(C,math.inf),FINAL):
        need(restart(u,after)==(a if u<=C else b),'gate')
    df=effect(par,b,low);dg=effect(par,b,high)
    need(abs(df-dg)<1e-10 and (row['request']-100)*dg>0,'observability')
    diff=None
    if independent:
        alt,ctrl=alternate(par,b,high)
        diff=[alt,abs(alt-dg),ctrl]
        need(max(diff[1:])<1e-9,'other derivation')
    undo=after[:20]+before[20:]
    need(undo==before,'bytes')
    need(restart(FINAL,undo)==a,'restored parent')
    return dict(u=row['u'],request=row['request'],context=par.tolist(),head=after.hex(),
        reset=b,life_bound=bound,delta=dg,numeric_gap=abs(df-dg),independent=diff,
        count_at_cut=float(M0),expected_first_after=float(first),static=row['status'])
def run(d,record):
    M=mount(d,d/'src')
    mp.mp.dps=70;mp.iv.dps=38
    raw=record.read_bytes()
    need(sha(raw)=='062be10e764cbf1262c0a9faca2a6192a970509fc838648ab35e0364e4202d3e','source')
    panel=json.loads(raw)
    low=rule(24);high=rule(56);rows=[]
    for i,r in enumerate(panel['prior']+panel['extra']):
        rows.append(solve(M,r,low,high,r['status']=='no-proposal'or i%16==0))
        if i%24==0:print(i,rows[-1]['life_bound'],rows[-1]['delta'],flush=True)
    save(d,'window_tail.json',dict(source=sha(raw),rows=rows,cut=C,horizon=FINAL))
