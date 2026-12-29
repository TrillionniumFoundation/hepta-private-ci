"""Matched hot-matrix control. Do not attribute cold reconstruction time to DCT."""
from spectral import *
from infer import verified_model
from program import episodes
from model import Native,save
import os,sys,tempfile
from time import perf_counter
from statistics import median


def timed(op,k=1):
    start=perf_counter()
    for _ in range(k):
        value=op()
    return (perf_counter()-start)/k,value


def paired(left,right,times,k=1):
    a=[];b=[]
    for _ in range(2):
        x=left()
        y=right()
    for i in range(times):
        for op,t in ([(left,a),(right,b)] if i%2==0 else [(right,b),(left,a)]):
            dt,_=timed(op,k)
            t.append(dt)
    return dict(resident=a,dct=b,ratio=median(a)/median(b),max_error=float(abs(x-y).max()))


def blocks(size):
    m=verified_model(size)
    z=Spectral(size)
    # Four already constructed operators. No recurrence, gates or bias.
    raw=[m.matrix(m.layers//2,j).T for j in range(4)]
    ops=[z.matrix(m.layers//2,j).T for j in range(4)]
    def test(k):
        v=np.random.default_rng(42).uniform(-1,1,(k,m.d)).astype(F)
        return paired(lambda:np.stack([v@w for w in raw]),
                      lambda:np.stack([v@w for w in ops]),7,4 if k==1 else 1)
    return dict(one=test(1),batch64=test(64),resident_bytes=sum(v.nbytes for v in raw))


def whole(op):
    m,z=verified_model('0.1B'),Spectral('0.1B')
    def store():
        return {(l,j):m.matrix(l,j) for l in range(m.layers) for j in range(4)}
    cost,cache=timed(store)
    m.matrix=lambda l,j:cache[l,j]
    def test(t):
        x=episodes(52811,1,t)
        def f(model):
            return model.predict(model.run(x,native=op)[0])
        return paired(lambda:f(m),lambda:f(z),7 if t==1 else 3)
    return dict(one=test(1),sequence64=test(64),preload_seconds=cost,
                resident_bytes=sum(v.nbytes for v in cache.values()))


if __name__=='__main__':
    check(os.environ.get('OPENBLAS_NUM_THREADS')=='1','BLAS thread count')
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp)
        runs={s:blocks(s) for s in SIZES}
        runs['full_0.1B']=whole(op)
        save(sys.argv[1],runs)
        for s,v in runs.items():
            print(s,v['one']['ratio'],(v.get('sequence64') or v.get('batch64'))['ratio'])
