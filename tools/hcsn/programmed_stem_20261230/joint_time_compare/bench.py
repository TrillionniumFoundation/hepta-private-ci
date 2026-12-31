from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E),str(E/"joint_transport")]
from panel import ACT,atom,powers,load,explain,require,sha,CUTOFF
from oracle import reference,projections,coupling
import ctypes as C,subprocess,os,time,statistics,platform

def compile_code(work,precision):
    out=work/"joint_time_compare"
    out.mkdir(parents=True,exist_ok=True,mode=0o700)
    code=D/"kernels.c"
    lib=out/(precision+"_"+sha(code.read_bytes())[:16]+".so")
    flags=["-O3","-std=c11","-fPIC","-shared","-fno-fast-math","-ffp-contract=off"]
    if precision=="f32":flags.append("-DSINGLE")
    subprocess.run(["cc",*flags,str(code),"-o",str(lib),"-lm"],check=True,
                   cwd=out,env={**os.environ,"TMPDIR":str(out)},capture_output=True)
    handle=C.CDLL(str(lib))
    for fname,types in dict(compile_rates="ippp",build_bank="ipippip",query_bank="ipipp",
                            build_cache="ipip",build_runs="ippp",query_runs="ipppipp",
                            query_cache="ipipipip").items():
        fun=getattr(handle,fname)
        fun.argtypes=[C.c_int if s=="i" else C.c_void_p for s in types]
        fun.restype=C.c_int if fname in ("build_cache","build_runs") else None
    return handle

def metric(x,y):
    import numpy as np
    require(np.isfinite(x).all())
    r=abs(x.astype("f8")-y)
    return dict(worst=float(r.max()),mean=float(r.mean()),
                middle_max=float(r[1::2].max()),violations=int((r>CUTOFF).sum()),passes=bool(r.max()<=CUTOFF))

def pointer(x):
    require(x.flags.c_contiguous)
    return C.c_void_p(x.ctypes.data)

def run_one(handle,tokens,dtype):
    import numpy as np
    table=atom(dtype)
    n=len(tokens)
    alpha=powers(129,dtype)
    y=reference(tokens,alpha)
    q=np.empty_like(alpha)
    size=q.itemsize
    literal,cost=projections(tokens,alpha,dtype)
    require(n<=65536 and (tokens<=ACT).all() and tokens.dtype==np.uint8)
    report=dict(literal=metric(literal,y),literal_cost=cost,methods={})
    trials={}
    def bench(name,builder,query,state,static,extras=None):
        builder();query()
        out=q.copy()
        observed=metric(out,y)
        report["methods"][name]=dict(state_bytes=state,model_table_bytes=static,**observed)
        if extras:report["methods"][name].update(extras)
        samples=[]
        for _ in range(7):
            t=time.perf_counter_ns()
            builder()
            v=time.perf_counter_ns()
            query()
            z=time.perf_counter_ns()
            samples.append([v-t,z-v])
        require(np.array_equal(out,q))
        trials[name]=samples
        return out
    first=pointer(tokens)
    constants=pointer(table)
    rates=pointer(alpha)
    result=pointer(q)
    for K in (9,33,65):
        rs=powers(K,dtype)
        w=np.empty((ACT,K,3),dtype=dtype)
        handle.compile_rates(K,constants,pointer(rs),pointer(w))
        data=pointer(w)
        master=None
        for i,head in enumerate(("hc","direct","compensated")):
            state=np.zeros(K*(1 if i==1 else 2),dtype=dtype)
            p=pointer(state)
            out=bench(head+str(K),lambda:handle.build_bank(n,first,K,constants,data,i,p),
                lambda:handle.query_bank(K,p,len(q),rates,result),
                state.nbytes,table.nbytes+w.nbytes,
                dict(sufficient_table_bytes=table.nbytes+(w.nbytes if i==0 else w.nbytes//3)))
            if i==0:
                master=out
                report["methods"][head+str(K)]["b_not_dropped"]=bool(np.ptp(state[K:])>0)
            if i==1:require(np.array_equal(master,out),"matched recursion")
    for name,mode,cap in [("kv",0,n),("tail",1,n),("kv_compensated",3,n),("replay",2,n),("window",0,2*65*size)]:
        cap=min(n,cap)
        cache=np.empty(cap,dtype="u1")
        cp=pointer(cache)
        out=bench(name,lambda:handle.build_cache(n,first,cap,cp),
            lambda:handle.query_cache(n,cp,cap,constants,len(q),rates,mode,result),cache.nbytes,
            table.nbytes,dict(query_scratch_or_lookup=ACT*size))
        if name=="kv":
            report["sparse_dense_max"]=float(abs(out-literal).max())
    run_codes=np.empty(n,dtype="u1")
    durations=np.empty(n,dtype="u4")
    c=pointer(run_codes);d=pointer(durations)
    cnt=handle.build_runs(n,first,c,d)
    bench("coalesce",lambda:handle.build_runs(n,first,c,d),
          lambda:handle.query_runs(cnt,c,d,constants,len(q),rates,result),
          cnt*5,table.nbytes,dict(allocated_bytes=5*n,runs=cnt))
    for name,z in trials.items():
        stats=report["methods"][name]
        stats["build_ns"]=statistics.median(v for v,w in z)
        stats["query_ns"]=statistics.median(w for v,w in z)
        stats["total_ns"]=statistics.median(v+w for v,w in z)
    return report,trials

def run(work):
    panels,identity=load(work)
    import numpy as np
    report=dict(source=identity,analysis=explain(),methods={},coupling={},queries=129,repeats=7,
         oracle_mantissa=int(np.finfo(np.longdouble).nmant),python=platform.python_version(),numpy=np.__version__)
    times={}
    for precision,dtype in [("f32",np.float32),("f64",np.float64)]:
        library=compile_code(work,precision)
        report["coupling"][precision]=coupling(panels["physical_256"],dtype)
        arms=report["methods"][precision]={}
        timing=times[precision]={}
        for k,seq in panels.items():
            arms[k],timing[k]=run_one(library,seq,dtype)
    return report,times

if __name__=="__main__":
    z,t=run(Path(sys.argv[1]).resolve())
    print(json.dumps(dict(results=z,times=t),sort_keys=True,separators=(",",":"),allow_nan=False))
