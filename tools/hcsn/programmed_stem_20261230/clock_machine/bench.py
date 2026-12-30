"""Five native CPU kernels share the entire input/output shape. Timing is descriptive."""
from time import perf_counter_ns,process_time_ns
from pathlib import Path
import platform,json,os,sys,statistics,ctypes as c
import numpy as np
from clock import load,load_dense,compact,H,pack
from bindings import Kernel,guard,ptr,ThetaMemory
from replay import actual
from hashlib import sha256

def run_case(k,dense,small,compiled,xs,host=False,measure=True):
    guard(xs.ndim==2 and 0<xs.shape[0]<=H and xs.shape[1]>0 and xs.max()<=2)
    steps,n=xs.shape
    # Each timed native call consumes T x N observations and writes T x N gains.
    out=np.empty_like(xs,dtype='<u4')
    base=(ptr(xs,'u1'),ptr(out,'<u4'),n,steps)
    wide=np.zeros((n,27),dtype='<u4')
    ids=np.zeros(n,dtype='<u2')
    ip=ptr(ids,'<u2')
    wp=ptr(wide,'<u4')
    offset,gains,moves=compiled
    args={
        'hia27':(k.lib.original,wide,(*base,k.t,k.w,k.op,wp)),
        'algebra27':(k.lib.original,wide,(*base,k.t,k.w,None,wp)),
        'direct':(k.lib.packed,ids,(*base,ptr(dense.low,'<u2'),ptr(dense.hi,'u1'),ip)),
        'minimal':(k.lib.minimal,ids,(*base,ptr(offset,'<u4'),ptr(moves,'<u2'),ptr(gains,'<u4'),ip)),
        'split':(k.lib.split,ids,(*base,ptr(small.prefix,'<u4'),ptr(small.suffix,'<u4'),ptr(small.mask,'u1'),ip)),
    }
    parent=ThetaMemory(backend='q24')
    def numpy_reference(mem):
        mem.reset()
        for i,x in enumerate(xs):
            out[i]=np.rint(np.minimum(1.,2*mem.step(.5*x,dt=.27))*65536)
    def immutable(bank):
        state=bank.open(n)
        for i,x in enumerate(xs):
            state=state.step(x)
            out[i]=state.gain()
    numpy_reference(parent)
    correct=out.copy()
    for name,(fn,state,a) in args.items():
        out.fill(0xffffffff)
        state.fill(0)
        fn(*a)
        guard(np.array_equal(out,correct))
        if state is wide:guard(np.array_equal(parent._state,wide))
    result=dict(steps=steps,columns=n,out_verified=out.size,inputs_sha256=sha256(xs.tobytes()).hexdigest(),
                output_sha256=sha256(correct.tobytes()).hexdigest())
    if not measure:return result
    # Native harness preallocation and input validation outside timing. Includes reset, ABI and stores.
    # Match repeat count within each case, rotate order to avoid one kernel always going first.
    reps=max(2,40000//out.size)
    def observe(fn,reps):
        a=process_time_ns()
        b=perf_counter_ns()
        for _ in range(reps):fn()
        wall=perf_counter_ns()-b
        cpu=process_time_ns()-a
        guard(np.array_equal(out,correct))
        return wall/out.size/reps,cpu/out.size/reps
    def summarize(rows):
        by_axis={}
        for idx,name in enumerate(['wall_ns','cpu_ns']):
            x=[v[idx] for v in rows]
            by_axis[name]=dict(min=round(min(x),3),median=round(statistics.median(x),3),max=round(max(x),3))
        return by_axis
    order=list(args)
    samples={name:[] for name in order}
    for j in range(11):
        for name in order:
            fn,state,a=args[name]
            def native():
                state.fill(0)
                fn(*a)
            v=observe(native,reps)
            if j:samples[name].append(v)
        order=order[1:]+order[:1]
    result['native']=dict(repeats_per_round=reps,rounds=10,
        per_column_generation={name:summarize(v) for name,v in samples.items()})
    if host:
        py_hia=ThetaMemory(backend='hia')
        refs=dict(theta_hia=lambda:numpy_reference(py_hia),theta_q24=lambda:numpy_reference(parent),
                  split_track=lambda:immutable(small),dense_track=lambda:immutable(dense))
        rows={}
        for name,fn in refs.items():
            fn()
            guard(np.array_equal(out,correct))
            rows[name]=summarize([observe(fn,1) for _ in range(5)])
        result['python']=dict(repeats_per_round=1,rounds=5,per_column_generation=rows)
    return result

def run():
    k=Kernel()
    a=load_dense()
    b=load()
    tables=compact(b.levels())
    guard(a.raw==pack(b.levels()))
    observed=actual()
    full=np.arange(3**H,dtype='<u4')
    cover=np.stack([(full//3**(H-i-1))%3 for i in range(H)]).astype('u1')
    # Independent timing examples. No actual fourth generation exists in the archive.
    rng=np.random.Generator(np.random.PCG64(260101))
    mix=np.concatenate((observed,rng.integers(0,3,(7,912),dtype='u1')))
    large=rng.integers(0,3,(10,8192),dtype='u1')
    def trial(xs,*args,**kw):return run_case(k,a,b,tables,xs,*args,**kw)
    return dict(environment=dict(architecture=platform.machine(),python=platform.python_version(),
                numpy=np.__version__,OMP_NUM_THREADS=os.getenv('OMP_NUM_THREADS'),
                OPENBLAS_NUM_THREADS=os.getenv('OPENBLAS_NUM_THREADS')),
        all_histories_not_timed=trial(cover,measure=False),
        actual_3=trial(observed,host=True),observed_plus_synthetic_10=trial(mix,host=True),
        synthetic_wide_10=trial(large),synthetic_single_10=trial(large[:,:1].copy()))

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
