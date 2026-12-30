"""Positive boundary memory written directly from the repository's theta spectrum."""
from pathlib import Path
import math,json,sys,base64,zlib
from hashlib import sha256
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from film_seek import check
TABLE=ROOT/'weights'/'film_theta.json'
N=4096
A=1<<20
S=1<<38
def sha(b):return sha256(b).hexdigest()
def construct():
    # Same positive log grid as theta_memory_20261229.memory.from_tolerance.
    eps=1.e-6
    a=math.pi/6
    h=2*math.pi*a/math.log1p(8/(math.cos(a)*eps))
    n=max(0,math.ceil(math.log(16*h/(math.pi*eps*-math.expm1(-h)))/h)-1)
    x=np.arange(-n,n+1,dtype='f8')*h
    e=np.exp(-abs(x))
    w=(2*h/math.pi)*e/(1+e*e)
    w/=w.sum()
    rates=np.exp(2*(x+math.log(.5)))
    # Kernel increments for a unit interval with impulse one minus exp(-rate).
    lag=np.arange(N,dtype='f8')
    taps=(np.exp(-lag[:,None]*rates)*(w*-np.expm1(-rates))).sum(axis=1)/2
    taps[0]+=.5
    v=np.rint(taps*S).astype('<i8')
    check(v.min()>=0 and 0<v.sum()<S,'positive contraction')
    data=v.tobytes()
    return dict(schema='hepta.acoustic.theta.q38.1',rho=.5,modes=len(x),tolerance=eps,
        taps=len(v),mass=int(v.sum()),peak=int(v[0]),sha256=sha(data),
        data=base64.b64encode(zlib.compress(data,9)).decode())
def load():
    q=json.loads(TABLE.read_bytes())
    data=zlib.decompress(base64.b64decode(q['data'],validate=True))
    v=np.frombuffer(data,dtype='<i8')
    check(sha(data)==q['sha256']=='ccb862b7cf470419b12cdf1d50cbbaa473280061ead5d30a21e9d689cc0a80bc' and len(v)==N and 0<=v.min() and v.sum()<S,'kernel')
    return v
def quantize(x):
    check(x.ndim==2 and x.shape[1]==20 and 0<len(x)<=N and np.max(abs(x))<=3 and
            np.isfinite(x).all(),'features')
    return np.rint(x.astype('f8')*A).astype('<i8')
def filter_int(v,taps):
    n=len(v)
    result=np.empty_like(v)
    for j,col in enumerate(v.T):
        r=np.convolve(col,taps[:n])[:n]
        result[:,j]=(r+S//2)//S
    return result
def response(rows):
    taps=load()
    return [(filter_int(quantize(x),taps).astype('<f4')/np.float32(A)) for x in rows]
if __name__=='__main__':
    if sys.argv[1:] == ['write']:
        with TABLE.open('x') as f:f.write(json.dumps(construct(),sort_keys=True,indent=1)+'\n')
    else:
        q=construct()
        check(sha(load().tobytes())==q.pop('sha256'),'pin')
        del q['data']
        print(json.dumps(q,sort_keys=True,indent=1))
