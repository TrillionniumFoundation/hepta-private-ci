"""Exchangeable causal expert mixture, using only archived sequence log likelihoods."""
from pathlib import Path
import numpy as np
import math,hashlib,argparse,json,io,zipfile

def check(ok):
    if not ok:raise ValueError('archive or arithmetic')

def fetch(ids,root,k):
    oid=ids[k];f=root/oid
    check(len(oid)==40 and set(oid)<=set('0123456789abcdef') and not f.is_symlink() and f.is_file() and f.stat().st_size<1000000)
    buf=f.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()==oid)
    return buf

def selected(buf,names,required):
    values={}
    with zipfile.ZipFile(io.BytesIO(buf))as z:
        ii=z.infolist()
        check(len(ii)==len(set(i.filename for i in ii))<=20)
        for k in names:
            row=z.getinfo(k+'.npy')
            check(row.file_size<400000)
            b=z.read(row)
            check(b[:8]==b'\x93NUMPY\x01\x00')
            sh,order,dtype=np.lib.format.read_array_header_1_0(io.BytesIO(b[8:]))
            check(sh==required and not order and dtype.kind in 'fiu')
            v=np.load(io.BytesIO(b),allow_pickle=False)
            check(np.isfinite(v).all())
            values[k]=v.astype(np.float64)
    return values

def integrated(u,v,a):
    # After t rows posterior position k records k latent choices of expert 1.
    w=np.array([0.]);logs=[]
    for t,(x,y) in enumerate(zip(u,v)):
        p=(np.arange(t+1)+a)/(t+2*a)
        nextw=np.full(t+2,-np.inf)
        nextw[:-1]=w+np.log1p(-p)-x
        nextw[1:]=np.logaddexp(nextw[1:],w+np.log(p)-y)
        peak=float(np.max(nextw));mass=peak+math.log(float(np.exp(nextw-peak).sum()))
        logs.append(-mass)
        w=nextw-mass
    check(abs(float(np.exp(w).sum())-1)<1.e-10)
    return math.fsum(logs)

def bench(u,v,denom,words=False):
    n=len(u);check(n==len(v) and min(np.min(u),np.min(v))>=0)
    left,right=map(math.fsum,(u,v))
    fixed=math.fsum(math.log(2)-np.logaddexp(-u,-v))
    uniform=integrated(u,v,1.)
    jeffreys=integrated(u,v,.5)
    check(abs(jeffreys-integrated(u[::-1],v[::-1],.5))<1e-7)
    floor=min(left,right,jeffreys)
    safe=floor-math.log(.25*math.exp(floor-left)+.25*math.exp(floor-right)+.5*math.exp(floor-jeffreys))
    # Sharp endpoint ratio for Jeffreys. This code uses log binomial, not an asymptotic expression.
    bound=n*math.log(4)-math.log(math.comb(2*n,n))
    check(safe<=min(left,right)+math.log(4)+1e-7)
    check(safe<=jeffreys+math.log(2)+1e-7)
    check(jeffreys<=min(left,right,fixed)+bound+1e-7)
    check(uniform<=min(left,right,fixed)+math.log(n+1)+1e-7)
    names=['left','right','equal_per_row','uniform','jeffreys','guarded']
    loss=dict(zip(names,[left,right,fixed,uniform,jeffreys,safe]))
    return dict(rows=n,denominator=denom,where_left_strictly_better=int(np.count_nonzero(u<v)),
        nll={k:round(v/denom,10)for k,v in loss.items()},
        ppl={k:round(math.exp(v/denom),7)for k,v in loss.items()}if words else None,
        total_regret_against_better_single={k:round(v-min(left,right),7)for k,v in loss.items()},
        bound_vs_any_constant_mixture_nats=round(bound+math.log(2),9),bound_vs_best_parent_nats=round(math.log(4),9))

def run(ids,cache):
    w=fetch(ids,cache,'P10512')
    check(hashlib.sha256(w).hexdigest()=='ece6d3b133cd0c1db8f51a9fc56413706c9660f5c9836a9391b33fc744152da1')
    z=selected(w,['hx_2048','sdpa_128','counts'],(1919,))
    count=z['counts'];check(np.all(count[:-1]==128)and count[-1]==64)
    out={'wiki':bench(z['hx_2048'],z['sdpa_128'],int(count.sum()),True)}
    report=json.loads(fetch(ids,cache,'R10536'))
    check(report['conditional_counts'][-1]==3933 and report['recordings']==7442)
    raw=fetch(ids,cache,'P10471')
    for label in ['epoch1','time60']:
        keys=[k+'_'+label+'_held_lp'for k in ['financial','sdpa_matched']]
        arrays=selected(raw,keys,(3933,17))
        u,v=[-arrays[k].sum(axis=1)for k in keys]
        out[label]=bench(u,v,len(u))
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('map',type=Path);p.add_argument('cache',type=Path)
    a=p.parse_args()
    print(json.dumps(run(json.loads(a.map.read_text()),a.cache),sort_keys=True,indent=1))
