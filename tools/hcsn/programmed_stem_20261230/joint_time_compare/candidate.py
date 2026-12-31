from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E),str(E/"joint_transport")]

# Independent follow-up. Original timing receipts are read-only.
from bench import pointer,metric
from panel import load,atom,powers,ACT,CUTOFF,require,sha
from oracle import reference,long_params
import ctypes as C,subprocess,os,statistics,time,math

def compile_candidate(work,prec):
    out=work/"joint_time_compare"
    out.mkdir(parents=True,exist_ok=True,mode=0o700)
    code=D/"cubic.c"
    lib=out/(prec+"_cubic_"+sha(code.read_bytes()+(D/"kernels.c").read_bytes())[:16]+".so")
    flags=["-O3","-std=c11","-fPIC","-shared","-fno-fast-math","-ffp-contract=off"]
    if prec=="f32":flags.append("-DSINGLE")
    subprocess.run(["cc",*flags,str(code),"-o",str(lib),"-lm"],check=True,
                   cwd=out,env={**os.environ,"TMPDIR":str(out)},capture_output=True)
    handle=C.CDLL(str(lib))
    for name,types in dict(compile_rates="ippp",cubic_build="ipppip",cubic_plan="ippp",cubic_query="ippp").items():
        f=getattr(handle,name)
        f.argtypes=[C.c_int if s=="i" else C.c_void_p for s in types]
        f.restype=None
    return handle

def fourth():
    # Four disjoint sign changes suffice since the polynomial has degree four.
    P=lambda x:(((x-10)*x+25)*x-15)*x+1
    F=lambda x:x*(1+x*(-7+x*(6-x)))*math.exp(-x)
    roots=[]
    for l,r in [(0,.1),(.1,1),(1,3),(3,8)]:
        require(P(l)*P(r)<0)
        for _ in range(50):
            m=(l+r)/2
            if P(l)*P(m)<=0:r=m
            else:l=m
        roots.append((l+r)/2)
    positive=sum(abs(F(x)) for x in roots)
    require(positive<2.26)
    return dict(roots=roots,positive=positive,real_upper=.448*2.26*(14*math.log(2)/31)**4/24)

def check_plan(lib,tab,coef,alpha,dtype):
    import numpy as np
    F=np.longdouble
    L,Q=long_params()
    n=len(alpha)
    idx=np.empty(n,dtype='i4');weights=np.empty((n,4),dtype=dtype)
    lib.cubic_plan(n,pointer(alpha),pointer(idx),pointer(weights))
    rates=np.exp2(-F(10)+np.arange(32,dtype=F)*14/31)
    p=-np.expm1(-tab[:,4,None].astype(F)*L[:,None]*rates[None,:])
    p_rel=float(abs(coef[:,:,0]/p-1).max())
    eq_abs=float(abs(tab[:,1]-Q).max())
    u=float(np.finfo(dtype).eps/2)
    pos=(np.log2(alpha.astype(F))+10)*31/14
    x=pos-idx
    require(idx.min()>=0 and idx.max()<=28 and x.min()>=0 and x.max()<=3)
    w=np.column_stack([np.prod(np.stack([(x-j)/(k-j) for j in range(4) if j!=k]),axis=0)
                       for k in range(4)])
    L1=float(abs(w).sum(axis=1).max())
    dw=float(abs(w-weights).sum(axis=1).max())
    require(p_rel<=32*u and eq_abs<=2*u and L1<2 and dw<=512*u)
    require((coef[:,:,0]>0).all() and (coef[:,:,0]<=1).all())
    # Conservative ceilings rather than an interval audit of the platform libm.
    upper=fourth()["real_upper"]+2*(40*u+65536*u*u)+512*u+20*u
    require(upper<CUTOFF)
    return dict(coef_rel=p_rel,level_abs=eq_abs,weight_l1=L1,
                weight_error_l1=dw,roundoff=u,conditional_uniform_ceiling=upper)

def execute(lib,tokens,q,tab,coef,expected,dtype):
    import numpy as np
    n=len(tokens)
    require(n<=65536 and tokens.dtype==np.uint8 and (tokens<=ACT).all())
    y=np.empty_like(q)
    p,q0,table,r,out=map(pointer,(tokens,q,tab,coef,y))
    outputs={}
    for mode,name in enumerate(["hc32_cubic","direct32_cubic"]):
        state=np.empty((3-mode)*32,dtype=dtype)
        a=pointer(state)
        def build():lib.cubic_build(n,p,table,r,mode,a)
        def query():lib.cubic_query(len(q),q0,a,out)
        build();query()
        require(np.isfinite(state).all())
        if mode==0:master=y.copy()
        else:require(np.array_equal(y,master))
        obs=metric(y,expected)
        trials=[]
        for _ in range(7):
            t=time.perf_counter_ns();build();v=time.perf_counter_ns()
            query();z=time.perf_counter_ns()
            trials.append([v-t,z-v])
        require(np.array_equal(y,master))
        outputs[name]=dict(state_bytes=state.nbytes,table_bytes=tab.nbytes+coef.nbytes,
               sufficient_table_bytes=tab.nbytes+(coef.nbytes//3 if mode else coef.nbytes),
               median_ns=statistics.median(sum(v) for v in trials),ns=trials,**obs)
    return outputs

def run(work):
    panels,ids=load(work)
    require(ids==json.loads((D/"RESULTS.json").read_text())["source"])
    import numpy as np
    result=dict(fourth=fourth(),replicas={})
    for prec,dtype in [('f32',np.float32),('f64',np.float64)]:
        lib=compile_candidate(work,prec)
        tab=atom(dtype);q=powers(129,dtype);s=powers(32,dtype)
        coef=np.empty((ACT,32,3),dtype=dtype)
        lib.compile_rates(32,pointer(tab),pointer(s),pointer(coef))
        limits=check_plan(lib,tab,coef,q,dtype)
        reports={}
        for k,seq in panels.items():
            truth=reference(seq,q)
            reports[k]=execute(lib,seq,q,tab,coef,truth,dtype)
        result["replicas"][prec]=dict(ceiling=limits,methods=reports)
    return result

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(",",":"),allow_nan=False))
