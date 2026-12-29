"""Two HIA reads share a single scale and a separate common coordinate."""
import math
import json
import random
import tempfile
from fractions import Fraction
from pathlib import Path
import numpy as np
from ..signed_q48_20261229.native import N,Q,load,read,Signed,identity,PUBLIC,need
from ..signed_q48_20261229.plan import S
from ..signed_q48_20261229.contrast import curve,reference
from ..signed_q48_20261229.joint import gram
from ..signed_q48_20261229.paired import scores

SEED=2026122954


def build(r,t):
    need(len(r)==N and r[0]>0 and all(a<b and math.isfinite(b) for a,b in zip(r,r[1:]))
         and 0<t and math.isfinite(t),"positive clock")
    slow=sum((v-r[0])*t<=1 for v in r)
    x,w=np.polynomial.legendre.leggauss(24)
    a,b=0.,min(t,1/r[-1])
    ww=[]
    tt=[]
    while True:
        h=(b-a)/2
        ww.extend(h*w)
        tt.extend(a+h*(1+x))
        if b==t: break
        a,b=b,min(t,2*b)
    u=np.array(tt)
    q=np.sqrt(ww)
    m=np.exp(-np.outer(u,r))
    m[:,1:slow]=m[:,:1]*np.expm1(-np.outer(u,np.asarray(r[1:slow])-r[0]))
    m*=q[:,None]
    scale=np.linalg.norm(m,axis=0)
    need(min(scale)>0 and np.isfinite(scale).all(),"degenerate")
    m/=scale
    basis,R=np.linalg.qr(m,mode='reduced')
    f=np.ascontiguousarray((R*scale).T)
    return f,slow,(basis,u,q,m.nbytes+basis.nbytes+R.nbytes)


def verify(f,slow,test,r,d,t,ref):
    basis,u,root,qr_io=test
    target=gram(r,t)
    stdev=np.sqrt(target.diagonal())
    full=f.copy()
    full[1:slow]+=f[0]
    cov=float(np.max(abs(full@full.T-target)/np.outer(stdev,stdev)))
    relation=0. if slow==1 else float(np.max(
        np.linalg.norm(full[1:slow]-full[0]-f[1:slow],axis=1)/stdev[0]))
    coef=np.array(d,dtype='f8')
    coef[0]=sum(d[:slow])
    signed=(coef/Q)@f
    diff=abs(float(signed@signed)/ref-1.)
    col=root*np.array([curve(r,d,float(tau)) for tau in u])
    truth=basis.T@col
    orth=float(np.linalg.norm(col-basis@truth)/math.sqrt(ref))
    return dict(dt=t,slow=int(slow),width=f.shape[1],factor_bytes=f.nbytes,nodes=len(u),
                qr_io_live_bytes=qr_io,covariance=cov,relation=relation,
                relative_variance=diff,projection=orth,reference=ref),truth


def exponent(x):
    return math.frexp(x)[1]-1 if x else 0


def consume(hia,y,weights,mass):
    # y[0] is the slow anchor. Do not subtract close X_i in binary64.
    ec=exponent(abs(float(y[0])))
    base=round(math.ldexp(float(y[0]),61-ec))
    e=exponent(float(np.max(abs(y[1:]))))
    q=[0]+[round(float(x)) for x in np.ldexp(y[1:],61-e)]
    joint=min(e,ec)
    need(max(abs(base),max(map(abs,q)))<2*S,"exponent bound")
    values=[]
    for row,m in zip(weights,mass):
        raw,near=hia.read(row,q)
        offset=(m*base)<<(ec-joint)
        ia=(raw<<(e-joint))+offset
        ib=((near*Q)<<(e-joint))+offset
        values.append((ia,ib))
    def physical(n):
        return math.ldexp(n/(Q*S),joint)
    raw_diff,round_diff=[physical(b-a) for a,b in zip(*values)]
    complete=[physical(z) for z in values[-1]]
    return raw_diff,round_diff,complete,max(abs(z).bit_length() for v in values for z in v)


def sample(hia,t,ref,rng,n):
    r=hia.lock['rates']
    a,b=hia.lock['rows'][0],hia.lock['rows'][-1]
    d=[v-u for u,v in zip(a,b)]
    f,slow,test=build(r,t)
    report,truth=verify(f,slow,test,r,d,t,ref)
    if not n:return report
    scale=.25/math.sqrt(max(1.,t))
    z=rng.standard_normal((n,f.shape[1]))
    y=(z@f.T)*scale
    ideal=(z@truth)*scale
    mass=[sum(w[:slow]) for w in [a,b]]
    raw=[]
    near=[]
    errs=[]
    peak=0
    for row in y:
        x,k,obs,bits=consume(hia,row,(a,b),mass)
        peak=max(peak,bits)
        raw.append(x)
        near.append(k)
        full=row.copy()
        full[1:slow]+=row[0]
        expected=math.fsum(float(v)*(w/Q) for v,w in zip(full,b))
        errs.extend(h-expected for h in obs)
    return dict(**report,n=n,calls=2*n,mass=mass,fast_mass=[Q-u for u in mass],
        peak_integer_bits=peak,raw=scores(np.asarray(raw),ideal),
        rounded=scores(np.asarray(near),ideal),complete=max(map(abs,errs)))

def run():
    lock=load()
    a=read(PUBLIC/'CONTRAST.json')['cases']
    b=read(PUBLIC/'REF48.json')
    g=random.Random(2026122952)
    need([x['dt'] for x in a]==lock['deltas'] and
        [x['dt'] for x in b]==[2.**g.uniform(-44.,44.) for _ in range(48)],'grid')
    rng=np.random.Generator(np.random.PCG64(SEED))
    with tempfile.TemporaryDirectory() as td:
        hia=Signed(td)
        rows=[sample(hia,x['dt'],float(x['decimal']),rng,n) for group,n in [(a,1024),(b,128)] for x in group]
        r=lock['rates']
        w=[y-x for x,y in zip(lock['rows'][0],lock['rows'][-1])]
        edges=[]
        for i in (1,2,8,32,64,96,128,150):
            t=1./(r[i]-r[0])
            for side in (-1,1):
                dt=t
                for _ in range(4):dt=math.nextafter(dt,0. if side<0 else math.inf)
                row=sample(hia,dt,float(reference(r,w,dt,75)),rng,0)
                need((row['slow']>i)==(side<0),'crossing')
                edges.append(dict(index=i,side=side,**row))
    peak={k:max(row[k] for row in rows+edges) for k in
          ('factor_bytes','qr_io_live_bytes','width','covariance','relation','relative_variance','projection')}
    peak.update({k:max(row[k] for row in rows) for k in ('peak_integer_bits','complete')})
    n=sum(x['n'] for x in rows)
    summary=dict(n=n,calls=sum(x['calls'] for x in rows),peak=peak)
    for k in ['raw','rounded']:
        summary[k]=dict(relative_rms=max(row[k]['relative_rms'] for row in rows),
                  zeros=sum(row[k]['zeros'] for row in rows),
                  signs=sum(row[k]['sign_disagreements'] for row in rows))
    summary['passed']=bool(peak['factor_bytes']<=183000 and peak['covariance']<1e-10
          and peak['relation']<1e-10 and peak['relative_variance']<1e-7 and peak['projection']<1e-7
          and peak['complete']<1e-12 and n==21504 and summary['calls']==2*n
          and all(summary[k]['relative_rms']<1e-3 and summary[k]['zeros']==summary[k]['signs']==0
                  for k in ['raw','rounded']))
    return dict(seed=SEED,summary=summary,hia=hia.read_info,switches=edges,grid=rows)

if __name__=='__main__':
    print(json.dumps(run(),indent=2,allow_nan=False))
