"""Compare approximate DCT and reference FP32 body on identical CPU events."""
from spectral import *
from time import perf_counter
from tempfile import TemporaryDirectory
import os, sys, json, platform
from model import load_model, inputs, readout, Native, save, sha
from program import episodes, pick
from score import load
from infer import verified_model


def run(m,x,op):
    tic=perf_counter()
    h,state=m.run(x,native=op)
    heads=m.predict(h)
    elapsed=perf_counter()-tic
    return h,state,heads,elapsed


def compare(a,b,x):
    hk,st,y,_=a
    fk,fs,z,_=b
    d=abs(y-z)
    def decision(v):
        return pick(v[:,:,5],x[:,:,16:20].astype(bool))
    aa,bb=decision(y),decision(z)
    # If max error is e then every ordered top-two margin moves by at most 2e.
    # Empty rows never propose. Sufficient for invariance, not a guarantee for new inputs.
    v=np.where(x[:,:,16:20].astype(bool),y[:,:,5].astype('d'),-np.inf)
    top=np.sort(v,axis=-1)
    mg=top[:,:,-1]-np.maximum(0,top[:,:,-2])
    unstable=(abs(mg-.04)<=2*np.max(d[:,:,5],axis=-1)+2e-7)
    return dict(state_count=st.size,state_words_changed=int((st!=fs).sum()),
        max_state_lsb=int(abs(st-fs).max()),max_key=float(abs(hk-fk).max()),
        max_head=float(d.max()),per_head=d.max(axis=(0,1,3)).tolist(),
        changed_actions=int((aa!=bb).sum()),ambiguous=int(unstable.sum()),
        n=aa.size,original_actions=aa.tolist())


def bench(size,op):
    from scipy import __version__
    m,w=load_model(size)
    fast=Spectral(size)
    check(np.array_equal(m.input,fast.input) and np.array_equal(m.head,fast.head),'I/O changed')
    one=episodes(72119,1,1)
    if isinstance(one,tuple): one=one[0]
    flow=episodes(87127,2,32)
    if isinstance(flow,tuple): flow=flow[0]
    times={'one':{},'sequence':{}}
    # One warmup per profile. Pair order alternated. Both include the native audit callback.
    profiles={'dense':m,'dct64':fast,'dct32':Spectral(size,False)}
    for name,obj in profiles.items():
        run(obj,one,op)
    for k in range(3):
        for name in (list(profiles) if k!=1 else list(reversed(profiles))):
            *_,dt=run(profiles[name],one,op)
            times['one'].setdefault(name,[]).append(dt)
    measured={name:run(obj,flow,op) for name,obj in profiles.items()}
    times['sequence']={k:v[-1] for k,v in measured.items()}
    diag={k:compare(measured['dense'],measured[k],flow) for k in ['dct64','dct32']}
    del measured
    # All archived titles. Group by length to avoid padding, independent zero state.
    titles=[r['events'] for r in load()]
    original=json.loads((SEMANTIC/'results'/'continuous.json').read_bytes())[size]
    decisions=json.loads((SEMANTIC/'results'/'decisions.json').read_bytes())[size]
    evidence=np.zeros((len(titles),4))
    start=perf_counter()
    for n in sorted(set(map(len,titles))):
        idx=[i for i,s in enumerate(titles) if len(s)==n]
        x,lens=inputs([titles[i] for i in idx])
        h,_=fast.run(x,native=op)
        evidence[idx]=readout(h,w,lens,op)
    seconds=perf_counter()-start
    delta=abs(evidence-original)
    return dict(size=size,semantic_matrix=digest(w),timing=times,numerical=diag,
        issues=dict(records=len(titles),steps=sum(map(len,titles)),
            duration=seconds,decisions_changed=int(sum(evidence.argmax(1)!=decisions)),
            dense_digest=sha(SEMANTIC/'results'/'continuous.json'),max_error=float(delta.max()),
            mean_error=float(delta.mean()),analytic_dct_digest=digest(evidence)),
        native_cumulative=dict(op.report),speedup_one64=float(np.median(times['one']['dense'])/
            np.median(times['one']['dct64'])),speedup_64ticks64=times['sequence']['dense']/
            times['sequence']['dct64'])


if __name__=='__main__':
    check(os.environ.get('OPENBLAS_NUM_THREADS')=='1','set one BLAS thread')
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=False)
    with TemporaryDirectory() as tmp:
        op=Native(tmp)
        for size in SIZES:
            v=bench(size,op)
            save(out/(size+'.json'),v)
            print(size,v['speedup_one64'],v['speedup_64ticks64'],v['issues'],flush=True)
        save(out/'versions.json',dict(python=platform.python_version(),numpy=np.__version__,
            scipy=scipy.__version__,machine=platform.machine(),blas_threads=1,hya=op.report))
