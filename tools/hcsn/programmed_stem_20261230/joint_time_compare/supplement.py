from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E),str(E/"joint_transport")]

# Post-run diagnostics. No modification to the original scores or timers.
from bench import compile_code,pointer,metric
from oracle import reference
from panel import load,atom,powers,real_parameters,ACT,CUTOFF,require,sha
import time,statistics

def audit():
    files=[("RESULTS.json","bd5edb657457bcdfc648b7a560d21bf000094a63af4b44729903e3a7027e58c6"),
           ("TIMES.json","c90bc673f23b1fa19e059c6f47a85c408d9a999e880228883dfec4987d580660")]
    for name,h in files:
        require(sha((D/name).read_bytes())==h,"receipts")
    z,t=[json.loads((D/name).read_text()) for name,h in files]
    tally={}
    for prec,panels in z["methods"].items():
        count=tally[prec]={}
        for panel,v in panels.items():
            methods=v["methods"]
            require(v["literal"]["passes"] and v["literal_cost"]["active"]==z["source"]["panel"][panel]["active"])
            require(set(t[prec][panel])==set(methods))
            for name,r in methods.items():
                times=t[prec][panel][name]
                require(len(times)==7 and min(min(x) for x in times)>0)
                for key,pos in (("build_ns",0),("query_ns",1),("total_ns",2)):
                    require(r[key]==statistics.median(x[pos] if pos<2 else sum(x) for x in times))
                require((r["worst"]<=CUTOFF)==r["passes"]==(r["violations"]==0))
                row=count.setdefault(name,dict(bad=0,failures=0,worst=0))
                row["bad"]+=int(not r["passes"])
                row["failures"]+=r["violations"]
                row["worst"]=max(r["worst"],row["worst"])
            for k in ('9','33','65'):
                for key in ("worst","mean","middle_max","violations"):
                    require(methods["hc"+k][key]==methods["direct"+k][key])
    return tally

def witness(panels):
    import numpy as np
    lam,s,_,_=real_parameters()
    scales=powers(129,np.float64)
    lengths=3**np.arange(7,-1,-1)
    ids=np.argmin(abs(np.log(scales[:,None]*2*lengths/4)),axis=0)
    # Earliest block is longest. The latest differing block dominates
    # any previous state, then the common suffix damps its separation.
    t=2*lengths*scales[ids]
    sep=np.ptp(s)*(1-np.exp(-lam[0]*t)-np.exp(-lam[2]*t))*np.exp(-.5*lam.max()*t)
    a=np.full((256,len(scales)),.5)
    for i,n in enumerate(lengths):
        k=2*(np.arange(256)[:,None]>>i & 1)
        a+=(-np.expm1(-2*n*lam[k]*scales))*(s[k]-a)
    observed=min(float(abs(a[j+1:]-v).max(axis=1).min()) for j,v in enumerate(a[:-1]))
    require(observed>=sep.min()>2*CUTOFF)
    A,B=panels["early_plus"],panels["early_minus"]
    require(np.array_equal(A[-2048:],B[-2048:]))
    ls=reference(A,scales[:1]);rs=reference(B,scales[:1])
    require(abs(ls[0]-rs[0])>.4)
    table=atom(np.float32)
    p=-np.expm1(-np.float32(scales[0])*table[0,0]*table[0,4])
    half=np.float32(.5)
    inc=p*(table[0,1]-half)
    v=reference(panels["micro"],scales[:1])[0]
    require(half+inc==half and v-.5>CUTOFF)
    return dict(window_floor=float(abs(ls[0]-rs[0])/2),
           packing=dict(lengths=lengths.tolist(),probe_indices=ids.tolist(),
                  lower=float(sep.min()),min_pair_linf=observed,total_histories=len(a)),
           micro=dict(alpha=float(scales[0]),gain=float(p),first_inc=float(inc),
                  half_ulp=float(np.spacing(half)/2),true_drift=float(v-.5)))

def single(lib,tokens,dtype,index=65):
    import numpy as np
    n=len(tokens)
    require(n==32768 and tokens.dtype==np.uint8 and (tokens<=ACT).all())
    query=powers(129,dtype)[index:index+1]
    expected=reference(tokens,query)
    tab=atom(dtype)
    y=np.zeros(1,dtype)
    q,table,seq,out=map(pointer,(query,tab,tokens,y))
    report=dict(alpha=float(query[0]),index=index,methods={})
    def record(name,build,answer):
        build();answer()
        v=float(y[0])
        pairs=[]
        for i in range(7):
            t=time.perf_counter_ns();build();s=time.perf_counter_ns()
            answer();u=time.perf_counter_ns()
            require(v==y[0])
            pairs.append([s-t,u-s])
        totals=[sum(pair) for pair in pairs]
        report["methods"][name]=dict(ns=pairs,min_ns=min(totals),
            median_ns=statistics.median(totals),max_ns=max(totals),
            absolute_error=float(abs(v-expected[0])))
    for k,head,i in [(65,"hc",0),(65,"direct",1),(65,"compensated",2),
                      (1,"prior_direct",1)]:
        # prior_direct alone is given the requested scale before history is consumed.
        rs=powers(k,dtype) if k>1 else query
        w=np.empty((ACT,k,3),dtype=dtype)
        lib.compile_rates(k,table,pointer(rs),pointer(w))
        a=np.empty(k*(1 if i==1 else 2),dtype=dtype)
        p=pointer(a);r=pointer(w)
        record(head+str(k),lambda:lib.build_bank(n,seq,k,table,r,i,p),
               lambda:lib.query_bank(k,p,1,q,out))
    cache=np.empty(n,dtype="u1")
    cp=pointer(cache)
    for name,mode in [("kv",0),("tail",1),("replay",2),("kv_compensated",3)]:
        record(name,lambda:lib.build_cache(n,seq,n,cp),
               lambda:lib.query_cache(n,cp,n,table,1,q,mode,out))
    return report

def run(work):
    summary=audit()
    panels,identity=load(work)
    require(identity==json.loads((D/"RESULTS.json").read_text())["source"])
    import numpy as np
    result=dict(audited=summary,witness=witness(panels),one_query={})
    for prec,dtype in [("f32",np.float32),("f64",np.float64)]:
        lib=compile_code(work,prec)
        result["one_query"][prec]=[single(lib,panels["physical_32768"],dtype,j) for j in [0,65,128]]
    return result

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(",",":"),allow_nan=False))
