"""Independent price calibration and finite-sample Bayes/constraint upper audit."""
from pathlib import Path
import math,json,hashlib,sys,time
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
import gp_bound as g
R=1<<23
SEED_A=843002736056
SEED_B=8376512451
KINDS=('total','each','majority')

def tags(n,data,kind):
    k=data[:,0].astype('i8');side=data[:,1].astype('i8')
    if kind=='total':return k
    return 3*k+1+side

def cap(n,key,kind):
    k=key if kind=='total' else key//3
    m=math.comb(n,k)
    copies=(1 if k*2==n else 2) if kind=='total' else 2
    if kind=='majority' and key%3!=2:return 0
    return (m//512)*copies/m

def pricing(a,n,kind):
    id0=tags(n,a,kind)
    price=np.zeros(3*(n//2+1))
    rho=a[:,2]
    gain=a[:,3].clip(min=0)
    scale=gain*rho
    for key in np.unique(id0):
        if kind=='majority' and key%3!=2:continue
        quota=cap(n,int(key),kind)
        ix=np.flatnonzero((id0==key)&(gain>0))
        if not len(ix):continue
        ix=ix[np.argsort(-scale[ix])]
        total=np.cumsum(1./rho[ix])/len(a)
        j=np.searchsorted(total,quota)
        if j<len(ix):price[key]=scale[ix[j]]
    return np.rint(price*(1<<32)).astype('i8')

def fixed(n,prices,kind):
    return sum(cap(n,int(i),kind)*float(c)/(1<<32) for i,c in enumerate(prices) if c)

def bounds(data,mode):
    # For integer t centered on an outward-rounded upper observation Y,
    # log(1+(u-Y)/8) >= (u-Y)/8 - 2/3*((u-Y)/8)^2.
    q=np.ceil((data+1e-9)*R).astype('i8')
    if np.max(abs(q))>R+2:raise ValueError('range')
    a=np.unique(q,return_counts=True)
    m1=sum(int(v)*int(n) for v,n in zip(*a))
    m2=sum(int(v)**2*int(n) for v,n in zip(*a))
    N=len(q)
    def ok(z):
        num=N*z-m1
        square=N*z*z-2*z*m1+m2
        return 3*num*(8*R)-2*square>=21*(8*R)**2
    lo=-R//4;hi=R//4
    if not ok(hi):return 1.
    while hi-lo>1:
        z=(lo+hi)//2
        if ok(z):hi=z
        else:lo=z
    return hi/R

def read(seed,count):
    tmp={32:[],96:[]}
    for n,a in g.draws(seed,count,verify=512):tmp[n].append(a)
    return {n:np.vstack(rows)for n,rows in tmp.items()}

def draw_bound(out):
    calibration=read(SEED_A,48)
    prices={n:{kind:pricing(calibration[n],n,kind) for kind in KINDS}for n in calibration}
    del calibration
    pins={n:{k:t.tolist()for k,t in z.items()}for n,z in prices.items()}
    data=(json.dumps(pins,sort_keys=True,separators=(',',':'))+'\n').encode()
    (out/'gp_prices.json').write_bytes(data)
    print(len(data),hashlib.sha256(data).hexdigest(),flush=True)
    batches=read(SEED_B,256)
    result={}
    for n,a in batches.items():
        diff=a[:,3];base=diff*a[:,4]
        gain=np.maximum(0,diff)-base
        pair=gain.reshape(-1,2).mean(1)
        report=dict(pairs=len(pair),bayes_gain_v2=float(np.maximum(0,diff).mean()),
            bayes_gain_v3=float(pair.mean()),bayes_lower=-bounds(-pair,'lower'),bayes_upper=bounds(pair,'upper'),
            v3_gain=float(base.mean()))
        for kind in KINDS:
            levels=prices[n][kind]
            bounds_bin=fixed(n,levels,kind)
            level=levels[tags(n,a,kind)]/(1<<32)
            dual=np.maximum(0,diff-level/a[:,2])-base
            y=dual.reshape(-1,2).mean(1)
            report[kind]=dict(price=bounds_bin,observed=float(y.mean()+bounds_bin),
                         upper=bounds(y,kind)+bounds_bin+1e-11)
        print(n,report,flush=True)
        result[str(n)]=report
    result['mixture']={kind:.5*(result['32'][kind]['upper']+result['96'][kind]['upper']) for kind in KINDS}
    result['v3_bayes_interval']=[.5*(result['32'][k]+result['96'][k]) for k in ('bayes_lower','bayes_upper')]
    result.update(training_seed=SEED_A,verification_seed=SEED_B,price_pairs=49152,verification_pairs=262144)
    payload=(json.dumps(result,sort_keys=True,indent=1)+'\n').encode()
    (out/'gp_dual.json').write_bytes(payload)
    print(len(payload),hashlib.sha256(payload).hexdigest())
if __name__=='__main__':draw_bound(Path(sys.argv[2]))
