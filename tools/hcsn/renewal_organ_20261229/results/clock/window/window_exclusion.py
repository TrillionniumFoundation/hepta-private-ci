"""Exclude ALL real-valued choices in three-parameter box using monotonicity."""
import mpmath as mp,math,json
from clock_draw import save,sha
from window_open import mount
from window_edit import need
iv=mp.iv
def up(x):
    f=math.nextafter(float(x.b),math.inf)
    need(iv.mpf(f)>=x.b,'outward')
    return f
def down(x):return -up(-x)
def cdf(z):
    # upper bound on Phi(-z). Domain z>=0. Any finite truncation is safe.
    need(z.a>=0,'negative argument')
    z=z.a
    w=z*z
    density=iv.exp(-w/2)/iv.sqrt(2*iv.pi)
    if z>=4:return (density/z).b
    poly=iv.mpf(1)
    for j in range(30,0,-1):poly=1+w*poly/(2*j+1)
    return (iv.mpf('.5')-z*density*poly).b
def ceiling(x,a,m,s,T):
    h=iv.mpf('.1')
    ans=iv.mpf(0)
    for j in range(30):
        t=T-j*h
        if t.b<=0:break
        if t.a<=0:t=t.b
        d=x+j*a
        r=s*iv.sqrt(t)
        u=(d-m*t)/r
        if u.a>=6:
            ans+=2*(30-j)*cdf(u)
            break
        ans+=cdf((d+m*t)/r)+iv.exp(-2*m*d/s**2)*cdf(u)
    return ans.b
def prove(M,row):
    iv.dps=38
    net=M.WindowNetwork()
    b=net.forward(M.baseline(),row['u'],row['T'])['contexts'][1]
    old=b['parameters']
    x,a,m,s,h,T=[iv.mpf(float(z))for z in old]
    obs=b['renewal']
    lower=iv.mpf(obs['outputs']['m'])-iv.mpf(obs['absolute_error_upper']['m'])-iv.mpf('1.e-8')
    need(m.a>0 and (x-m*T).a>0,'assumptions')
    k=2*m/s**2
    B=iv.exp(-k*x)/(1-iv.exp(-k*a))
    cap=B*(iv.mpf(row['request'])/100+iv.mpf('1e-7'))
    n=0
    intervals=[]
    def branch(j,p):
        nonlocal n
        n+=1
        need(p<25,'refine')
        lo=iv.mpf('.6')+iv.mpf('.4')*j/(1<<p)
        hi=iv.mpf('.6')+iv.mpf('.4')*(j+1)/(1<<p)
        w=2*m/lo.a**2
        frac=iv.exp(-w*x)/cap
        if frac.a>=1:
            intervals.append([j,p,'lifetime']);return
        need(frac.b<1,'near degeneracy')
        A=-iv.ln(1-frac)/w
        if A.a>iv.mpf('1.25'):
            intervals.append([j,p,'box']);return
        reset=max(iv.mpf('.5'),A.a)
        max_count=ceiling(x,reset,m,hi.b,T)
        margin=lower-max_count
        if margin.a>0:
            intervals.append([j,p,down(margin)]);return
        branch(j*2,p+1)
        branch(j*2+1,p+1)
    branch(0,0)
    end=0
    for j,p,_ in intervals:
        need(j<<(25-p)==end,'gap')
        end=(j+1)<<(25-p)
    need(end==1<<25,'cover')
    min_gap=min(g for _,_,g in intervals if isinstance(g,float))
    print(row['T'],len(intervals),min_gap,flush=True)
    return dict(u=row['u'],request=row['request'],context=old.tolist(),nodes=n,
        min_gap=min_gap,leaves=intervals)
def run(d,record):
    M=mount(d,d/'src')
    raw=record.read_bytes()
    need(sha(raw)=='062be10e764cbf1262c0a9faca2a6192a970509fc838648ab35e0364e4202d3e','panel')
    f=json.loads(raw)
    rows=[prove(M,r)for r in f['prior']+f['extra']if r['status']=='no-proposal']
    need(len(rows)==12,'panel')
    save(d,'window_exclusion.json',dict(source=sha(raw),rows=rows))
