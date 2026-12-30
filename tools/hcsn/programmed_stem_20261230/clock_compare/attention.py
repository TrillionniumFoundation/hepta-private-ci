"""Single-position and impulse attention. Time keys are shared across all columns."""
import json
import numpy as np
from proofs import HERE,Q,Kernel
from clock import load,H
from replay import actual

def softmax(x):
    v=np.exp(x-np.max(x,axis=-1,keepdims=True))
    return v/np.sum(v,axis=-1,keepdims=True)

def design(n,k):
    h=k.T.astype(float)/Q
    p=1-h
    age=np.arange(n-1,-1,-1)
    amp=np.asarray([(k.W*h*(p**d)).sum() for d in age])
    score=np.r_[1.-amp.sum(),amp]
    assert (score>0).all()
    logits=np.ones((1,1))@np.log(score[None,:])
    impulse=softmax(logits)[0,1:]
    assert np.max(abs(impulse-amp))<2e-15
    linear=(np.ones((1,1))@(-np.log(3.)*np.arange(n)[None,:])) if n<=H else None
    pos=softmax(linear)[0] if linear is not None else None
    return impulse,pos

def key(n):
    time=np.arange(n,dtype=float)
    return np.column_stack((time,-time*time))

def point(t,v,keys,sharpness=3.):
    assert len(v)==len(keys) and 0<=t<len(keys)
    q=np.array([[2*t*sharpness,sharpness]])
    u=softmax(q@keys.T)
    return (u@v)[0]

def trits(n):
    x=np.arange(3**n,dtype='u4')
    return np.stack([x//3**(n-i-1)%3 for i in range(n)]).astype('u1')
def publish(y):return np.rint(np.minimum(1.,y)*65536).astype('i8')

def evaluate(xs,k,bank):
    n,b=xs.shape
    assert n<=10 and xs.dtype==np.uint8 and xs.max()<=2
    impulse,alpha=design(n,k)
    att=(alpha@xs)/alpha[-1]
    state=bank.open(b)
    for row in xs:state=state.step(row)
    rank=np.rint(att).astype('u4')
    assert np.array_equal(rank,state.ids())
    exact=bank.lookup(n,rank).astype('i8')
    assert np.array_equal(exact,state.gain())
    linear=publish(impulse@xs)
    assert (linear>=exact).all()
    err=linear-exact
    assert err.max()<=1
    focus=key(n)
    z=point(0,xs,focus)
    assert np.array_equal(np.rint(z),xs[0])
    touched=np.flatnonzero(err)
    first=int(touched[0]) if touched.size else None
    return dict(age=n,columns=b,exact=int(np.sum(linear==exact)),linear_miss=int(len(touched)),
                max_linear_error=int(err.max()),max_address_error=float(np.max(np.abs(att-rank))),
                max_first_key_error=float(np.max(np.abs(z-xs[0]))),address_miss=0,
                first_miss=[first,int(exact[first]),int(linear[first])] if first is not None else None)

def stream(xs,k):
    n,b=xs.shape
    a=np.zeros((b,27),dtype='u4')
    t=k.T.astype('i8')
    v=np.zeros_like(a,dtype=float)
    f=t/Q
    for x in xs:
        a=(a*(Q-t)+t*x[:,None]*(Q//2))//Q
        v=v*(1-f)+x[:,None]*f
    target=np.rint(np.minimum(65536.,(a@k.W)/128)).astype('i8')
    impulse,_=design(n,k)
    next_y=impulse@xs
    assert np.allclose(next_y,v@k.W,rtol=1e-12,atol=1e-12)
    q=publish(next_y)
    remain=np.maximum(np.abs((v@k.W)-next_y),0.)
    keypos=key(n)
    z=0.
    for r in (0,n//2,n-1):
        u=point(r,xs,keypos)
        assert np.array_equal(np.rint(u),xs[r])
        z=max(z,float(np.max(np.abs(u-xs[r]))))
    residual=2*65536/Q*np.sum(k.W*np.minimum(n,1/f)*(f<1))
    return dict(age=n,columns=b,unrounded_envelope_ticks=float(residual),max_float_vs_dot=float(remain.max()),
        linear_miss=int(np.sum(q!=target)),max_ticks=int(np.max(np.abs(q-target))),
        max_point_error=z,wrong_point=0)

def mixed():
    generator=np.random.Generator(np.random.PCG64(310271))
    return np.concatenate((actual(),generator.integers(0,3,size=(H-3,912),dtype='u1')))

def wide(n):return np.random.Generator(np.random.PCG64(11981+n)).integers(0,3,size=(n,128),dtype='u1')

def summarize():
    k=Kernel()
    b=load()
    x=actual()
    alpha,a=design(H,k)
    short=[evaluate(trits(i),k,b) for i in range(1,H+1)]
    bad=np.array([[2.],[0.],[2.]])
    assert np.rint(point(1,bad,key(3),1.)[0])!=bad[1,0]
    return dict(impulse_at_age10=alpha.tolist(),trits_at_age10=a.tolist(),all=short,
        all_misses=sum(v['linear_miss'] for v in short),
        observed=[evaluate(x[:i],k,b) for i in range(1,4)],mixed=evaluate(mixed(),k,b),
        long=[stream(wide(i),k) for i in (128,512,4096)],
        weak_key_witness=float(point(1,bad,key(3),1.)[0]))
if __name__=='__main__':print(json.dumps(summarize(),sort_keys=True,indent=1))
