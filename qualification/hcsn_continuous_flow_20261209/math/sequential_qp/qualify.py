"""Verify sequential frozen-target QP edits, with single-thread paired CPU timings."""
from pathlib import Path
from hashlib import sha256
import os,sys,datetime,json,time,traceback
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
UP=ROOT/"label_boundary"
sys.path.insert(0,str(ROOT))
import numpy as np
import scipy
from scipy.special import expit
from threadpoolctl import threadpool_info
from label_boundary import study
from head import solve,moments,V,LAM,EPS,feasible_exact

ORDERS=[("UPDATE","REFIT","ONCE"),("REFIT","ONCE","UPDATE"),("ONCE","UPDATE","REFIT"),
        ("REFIT","UPDATE","ONCE"),("ONCE","REFIT","UPDATE")]
def clock(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def digest(p): return sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads(p.read_text())
def check(v,label):
    if not v: raise ArithmeticError(label)
def maxabs(x): return float(np.max(np.abs(x)))
def pin(data,r):
    fp=HERE/"SOURCE_MANIFEST.json"
    m=load(fp)
    r["source_manifest_sha256"]=digest(fp)
    for k,v in m["source_sha256"].items(): check(digest(HERE/k)==v,k)
    for k,v in m["upstream_sha256"].items(): check(digest(UP/k)==v,k)
    for k,v in load(UP/"SOURCE_MANIFEST.json")["files"].items(): check(digest(ROOT/k)==v,k)
    files=[data/a/b for a in ("training","public_test") for b in ("inputs.bin","labels.u8")]
    check([digest(p) for p in files]==m["raw_blob_hashes"],"raw blobs")
    env={k:os.getenv(k) for k in ["OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"]}
    pools=threadpool_info()
    r["runtime"]={"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,"environment":env,
      "threadpools":[{k:x.get(k) for k in ("user_api","internal_api","num_threads","version","threading_layer","architecture")} for x in pools]}
    check(set(env.values())=={"1"} and pools and all(x["num_threads"]==1 for x in pools),"single thread")
    check(study.lam==LAM,"penalty")

def prepare(data,r,save):
    x,y,split=study.data(data)
    fit=split==0
    check(len(x)==10992 and int(fit.sum())==5995,"sizes")
    check(np.array_equal(y,save["y"]) and np.array_equal(split,save["split"]),"labels and split")
    field=study.Field(x)
    info={}
    for name,H,mean,sd in study.features(x,fit,info):
        if name=="renewal": break
    check(name=="renewal" and H.shape==(10992,209),"dictionary")
    check(maxabs(mean-save["mean_renewal"])<1e-12 and maxabs(sd-save["sd_renewal"])<1e-12,"saved moments")
    check(info["centers"]==load(UP/"RESULT.json")["centers"],"centers")
    Y=np.eye(10)[y[fit]]
    codes=2*Y-1
    cuts=[field.f.cell.solve_stationary(field.L+field.d*expit(q)).threshold for q in (-1.,1.)]
    _,U,N,_=field.values(np.where(Y>0,cuts[1],cuts[0]),fit)
    T=np.ascontiguousarray(np.stack([U,N,codes],axis=2))
    Hf=np.ascontiguousarray(H[fit])
    r["design"]={"n":len(T),"d":Hf.shape[1],"heads":10,"cached_H_bytes":Hf.nbytes,"cached_T_bytes":T.nbytes,
         "H_sha256":sha256(Hf.tobytes()).hexdigest(),"T_sha256":sha256(T.tobytes()).hexdigest(),
         "column_order":["positive_U","negative_N","code"],"cuts":cuts,
         "saved_renewal_mean_max_difference":maxabs(mean-save["mean_renewal"]),
         "saved_renewal_std_max_difference":maxabs(sd-save["sd_renewal"]),
         "fit_center_count":len(info["centers"])}
    return Hf,T,H,Y,field,fit,split,y

def trajectory(name,H,T,ends):
    prefix=list(ends if name!="ONCE" else ends[-1:])
    state=None
    start=0
    records=[]
    c0=time.process_time_ns()
    w0=time.perf_counter_ns()
    for stop in prefix:
        left=start if name=="UPDATE" else 0
        c=time.process_time_ns()
        w=time.perf_counter_ns()
        if name=="UPDATE" and state is not None:
            state.add(moments(H[left:stop],T[left:stop]))
        else:
            state=moments(H[left:stop],T[left:stop])
        W,u=solve(state)
        elapsed=time.perf_counter_ns()-w
        cpu=time.process_time_ns()-c
        records.append({"rows_touched":stop-left,"prefix_size":stop,"wall_ns":elapsed,"cpu_ns":cpu})
        start=stop
    wall=time.perf_counter_ns()-w0
    cpu=time.process_time_ns()-c0
    return {"wall_ns":wall,"cpu_ns":cpu,"prefixes":records},W,u

def summarize(r):
    def stats(xs):
        return {"min":float(min(xs)),"median":float(np.median(xs)),"max":float(max(xs))}
    results={}
    for metric in ("wall_ns","cpu_ns"):
        rows=r["paired"]
        d={name:stats([x["times"][name][metric] for x in rows]) for name in ORDERS[0]}
        for top,bottom in [("REFIT","UPDATE"),("UPDATE","ONCE"),("REFIT","ONCE")]:
            d[top+"_over_"+bottom]=stats([x["times"][top][metric]/x["times"][bottom][metric] for x in rows])
        for name in ORDERS[0][:2]:
            d[name+"_prefix_medians"]=[float(np.median([x["times"][name]["prefixes"][j][metric] for x in rows]))
                                       for j in range(8)]
        results[metric]=d
    return results

def validate_point(H,T,W,u,ref):
    n=len(T)
    Wr,ur=ref
    B=T[:,:,:2]
    z=T[:,:,2]
    def res(W,u): return H@W+np.sum(B*u.T[None,:,:],axis=2)-z
    def objective(W,u):
        return .5*((res(W,u)**2).mean(axis=0)+LAM*((W*W).sum(axis=0)+(u*u).sum(axis=0)))
    err=res(W,u)
    dw=H.T@err/n+LAM*W
    du=np.einsum("nki,nk->ik",B,err)/n+LAM*u
    gap=np.einsum("ik,vki->vk",du,V[:,None,:]-u.T[None,:,:])
    vals={"W_difference":maxabs(W-Wr),"u_difference":maxabs(u-ur),
          "objective_per_head":objective(W,u).tolist(),"max_mean_objective_difference":maxabs(objective(W,u)-objective(Wr,ur)),
          "max_weight_gradient":maxabs(dw),"max_gain_directional_violation":max(0.,float(-gap.min())),
          "exact_binary_triangle":all(feasible_exact(a,EPS) for a in u.T)}
    return vals

def validate_final(field,save,tag,H,split,y,W,u):
    id=save["names"].tolist().index("renewal_QP")
    a=H@W
    v,c,mid,res=field.exact(a,u)
    prior=save["v"][id]
    ranks=np.argsort(-v,axis=1,kind="stable")
    ranks0=np.argsort(-prior,axis=1,kind="stable")
    order=np.any(ranks!=ranks0,axis=1)
    rows={}
    for j,label in enumerate(["fit","validation","public"]):
        sel=split==j
        rows[label]={"n":int(sel.sum()),"correct":int((ranks[sel,0]==y[sel]).sum()),
                     "top1_differences":int((ranks[sel,0]!=ranks0[sel,0]).sum()),"order_differences":int(order[sel].sum())}
    return {"W_difference":maxabs(W-save["W_renewal_QP"]),"u_difference":maxabs(u-save["u"][id]),
            "score_difference":maxabs(v-prior),"root_residual":res,"affine_difference":maxabs(a-save["a"][id]),
            "threshold_difference":maxabs(c-save["c"][id]),"order_differences":int(order.sum()),"splits":rows}

def execute(data,r,arr):
    pin(data,r)
    with np.load(UP/"saved.npz",allow_pickle=False) as save:
        H,T,Hfull,Y,field,fit,split,y=prepare(data,r,save)
        ends=np.cumsum([len(a) for a in np.array_split(np.arange(len(H)),8)]).tolist()
        r["prefix_sizes"]=ends
        arr["ends"]=np.array(ends)
        r["schedule"]={"UPDATE":{"design_rows":len(H),"cholesky":8},"REFIT":{"design_rows":sum(ends),"cholesky":8},
                       "ONCE":{"design_rows":len(H),"cholesky":1}}
        r["warmup"]={}
        for name in ORDERS[0]: r["warmup"][name]=trajectory(name,H,T,ends)[0]
        r["paired"]=[]
        last={}
        for order in ORDERS:
            row={"order":order,"times":{}}
            r["paired"].append(row)
            for name in order:
                stats,W,u=trajectory(name,H,T,ends)
                row["times"][name]=stats
                if name in last: check(maxabs(W-last[name][0])==0 and maxabs(u-last[name][1])==0,"repeat")
                last[name]=(W,u)
        r["summaries"]=summarize(r)
        state=None
        start=0
        r["prefix_checks"]=[]
        for j,stop in enumerate(ends):
            chunk=moments(H[start:stop],T[start:stop])
            if j==0: state=chunk
            else: state.add(chunk)
            refit=moments(H[:stop],T[:stop])
            check(state.count==refit.count==stop,"count")
            if j==0:
                r["payload"]={"moment_numeric_bytes_with_int64_count":state.payload(),
                    "gram_bytes":state.gram.nbytes,"cross_bytes":state.cross.nbytes,"blocks_bytes":state.blocks.nbytes,
                    "max_batch_design_bytes":(H.shape[1]+T.shape[1]*3)*8*stop,
                    "full_fit_design_bytes":H.nbytes+T.nbytes,"single_model_weight_and_gain_bytes":8*(H.shape[1]+2)*10}
            select=np.zeros_like(fit)
            select[np.flatnonzero(fit)[:stop]]=True
            W0,u0,_=study.solve(H[:stop],Y[:stop],"QP",field,select)
            diffs=[maxabs(a-b) for a,b in zip(state.save(),refit.save())]
            checkitem={"n":stop,"stats_max_abs_delta_gram_cross_blocks":diffs}
            r["prefix_checks"].append(checkitem)
            for label,A in [("UPDATE",state),("REFIT",refit)]:
                W,u=solve(A)
                rec=validate_point(H[:stop],T[:stop],W,u,(W0,u0))
                checkitem[label]=rec
                check(max(rec["W_difference"],rec["u_difference"])<1e-7 and rec["exact_binary_triangle"],"prefix theta")
                check(max(rec["max_mean_objective_difference"],rec["max_weight_gradient"],
                          rec["max_gain_directional_violation"])<1e-8,"prefix optimality")
                arr[f"{label}_{j}_W"]=W
                arr[f"{label}_{j}_u"]=u
                if stop==len(H):
                    check(maxabs(W-last[label][0])==0 and maxabs(u-last[label][1])==0,"timed model")
            arr[f"reference_{j}_W"]=W0
            arr[f"reference_{j}_u"]=u0
            for suffix,a in zip(["gram","cross","blocks"],state.save()): arr[f"UPDATE_{j}_"+suffix]=a
            start=stop
        r["final"]={}
        for name,(W,u) in last.items():
            vals=validate_final(field,save,name,Hfull,split,y,W,u)
            r["final"][name]=vals
            check(max(vals["W_difference"],vals["u_difference"],vals["score_difference"])<1e-7 and
                  vals["order_differences"]==0 and vals["root_residual"]<1e-9,"saved agreement")
            arr[name+"_W"]=W
            arr[name+"_u"]=u
        rows=[p[a] for p in r["prefix_checks"] for a in ["UPDATE","REFIT"]]
        r["validation_max"]={k:max(s[k] for s in rows) for k in ["W_difference","u_difference",
                        "max_mean_objective_difference","max_weight_gradient","max_gain_directional_violation"]}

def main():
    if len(sys.argv)!=3: raise ValueError("DATA_DIR NEW_RUN_DIR")
    data=Path(sys.argv[1])
    out=Path(sys.argv[2]).resolve()
    if out.parent!=HERE: raise ValueError("choose a new child directory")
    out.mkdir(exist_ok=False)
    r={"schema":"hepta.hx.sequential.qp.v1","started_utc":clock(),"status":"running"}
    arr={}
    try:
        execute(data,r,arr)
        r["status"]="passed"
    except BaseException:
        r.update({"status":"failed","error":traceback.format_exc()})
        raise
    finally:
        if arr:
            np.savez_compressed(out/"evidence.npz",**arr)
            r["evidence_sha256"]=digest(out/"evidence.npz")
        r["finished_utc"]=clock()
        with (out/"RESULT.json").open("x") as f:
            json.dump(r,f,indent=2,allow_nan=False);f.write("\n")
        print(r["status"],digest(out/"RESULT.json"))
        print(json.dumps({k:r.get(k) for k in ["runtime","payload","summaries","validation_max","final"]},indent=2))
if __name__=="__main__": main()
