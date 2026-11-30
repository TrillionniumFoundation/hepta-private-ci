"""Conditional within-trial spike jitter with donor-level paired inference."""
import argparse
import ctypes
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
import numpy as np
from verify_sources import load,sha

TOL=np.array([.002,.005,.010,.020,.050])
GAPS_MS=(2,0,5)
REPS=19999
SEED=20261130


def greedy(pred,obs,tol):
    i=j=k=0
    while i<len(pred) and j<len(obs):
        d=pred[i]-obs[j]
        if d < -tol:i+=1
        elif d >tol:j+=1
        else:i+=1;j+=1;k+=1
    return k


def optimal(pred,obs,tol):
    # Independent dynamic programming check of maximum matching cardinality.
    a=np.zeros((len(pred)+1,len(obs)+1),dtype=int)
    for i,p in enumerate(pred,1):
        for j,o in enumerate(obs,1):
            a[i,j]=max(a[i-1,j],a[i,j-1],a[i-1,j-1]+int(abs(p-o)<=tol))
    return int(a[-1,-1])


def summarize(test, sims, donors, denom):
    # Each donor contributes its own F1, independently of trial and spike counts.
    # Both denominators are fixed under the conditional randomization.
    obs_f1=2*test/denom[:,None]
    sim_f1=2*sims/denom[None,:,None]
    obs=obs_f1.mean(axis=0);null=sim_f1.mean(axis=1)
    panel=np.concatenate((obs[None,:],null))
    # Centering/scaling includes observed and surrogate datasets symmetrically.
    z=(panel-panel.mean(axis=0))/panel.std(axis=0,ddof=1)
    max_null=z.max(axis=1)
    pa=(panel>=panel[0]-1e-14).mean(axis=0)
    adjusted=np.mean(max_null[:,None]>=z[0][None,:]-1e-13,axis=0)
    d=obs_f1-sim_f1.mean(axis=0)
    # Approximate CIs over resampled donors for the excess over expected jitter.
    rng=np.random.default_rng(SEED+33)
    boot=d[rng.integers(0,len(d),size=(20000,len(d)))].mean(axis=1)
    omit=(d.sum(axis=0)-d)/(len(d)-1)
    pooled=sims.sum(axis=1);pct=np.quantile(pooled,[.025,.975],axis=0)
    out={}
    for i,tol in enumerate(TOL):
        out[str(round(tol*1000))]={"observed_matches":int(test[:,i].sum()),
          "jitter_mean_matches":float(pooled[:,i].mean()),"jitter_count_95_range":pct[:,i].tolist(),
          "pooled_upper_p":float((1+np.sum(pooled[:,i]>=test[:,i].sum()))/(len(sims)+1)),
          "observed_donor_mean_F1":float(obs[i]),"jitter_donor_mean_F1":float(null[:,i].mean()),
          "donor_mean_excess_F1":float(d[:,i].mean()),
          "excess_donor_bootstrap_95ci":np.quantile(boot[:,i],[.025,.975]).tolist(),
          "excess_leave_one_donor_out_range":[float(omit[:,i].min()),float(omit[:,i].max())],
          "donors_positive":int((d[:,i]>1e-14).sum()),"donors_negative":int((d[:,i]<-1e-14).sum()),
          "upper_p_donor_equal":float(pa[i]),"upper_p_maxT_5_tolerances":float(adjusted[i]),
          "per_donor":{key:{"actual":int(test[j,i]),"jitter_mean":float(sims[:,j,i].mean()),
                          "excess_F1":float(d[j,i]),"F1_denominator":int(denom[j])}
                       for j,key in enumerate(donors)}}
    return out


def main():
    ap=argparse.ArgumentParser();ap.add_argument("root",type=Path,nargs="?",help="Optional full original research cache");ap.add_argument("--output",type=Path,default=Path("jitter_results.json"))
    ap.add_argument("--window-ms",type=int,choices=(25,50,100,200),default=200)
    ap.add_argument("--gaps",type=int,nargs="+",choices=GAPS_MS,default=GAPS_MS)
    here=Path(__file__).resolve().parent
    ap.add_argument("--panel",type=Path,default=here/"trial_panel.json")
    ap.add_argument("--binding",type=Path,default=here/"source_validation.json")
    args=ap.parse_args()
    if args.root is not None:
        trials,meta=load(args.root.resolve())
    else:
        meta=json.loads(args.binding.read_text())
        assert sha(args.panel)==meta["trial_panel_sha256"]
        trials=json.loads(args.panel.read_text())["trials"]
        for t in trials:
            t["grid"]=np.array(t["grid"],dtype=np.int64)
            t["true"]=np.array(t["true"],dtype=float)
            t["pred"]=np.array(t["pred"],dtype=float)
            assert np.array_equal(t["grid"],np.rint(t["true"]*t["fs"]).astype(np.int64))
    donors=sorted(set(t["donor"] for t in trials))
    observed=np.zeros((len(donors),len(TOL)),dtype=int); counts=np.zeros((len(donors),2),dtype=int)
    shifted=0
    for t in trials:
        j=donors.index(t["donor"]); p,o=t["pred"],t["true"]
        counts[j]+=np.array([len(p),len(o)])
        for k,v in enumerate(TOL):
            m=greedy(p,o,v);assert m==optimal(p,o,v);observed[j,k]+=m
        ps=p+.1;shifted+=greedy(ps[ps<t["n"]*.005],o,.010)
    assert counts[:,0].sum()==1174 and counts[:,1].sum()==2059 and observed[:,2].sum()==170 and shifted==163
    src=Path(__file__).with_name("conditional_jitter.cpp")
    result={}
    with tempfile.TemporaryDirectory() as tmp:
        so=Path(tmp)/"conditional.so";subprocess.run(["c++","-O3","-std=c++17","-shared","-fPIC",str(src),"-o",str(so)],check=True)
        f=ctypes.CDLL(str(so)).simulate
        i=ctypes.c_int;r=np.ctypeslib.ndpointer(np.float64,1,flags="C_CONTIGUOUS")
        u=np.ctypeslib.ndpointer(np.int64,1,flags="C_CONTIGUOUS")
        y=np.ctypeslib.ndpointer(np.int32,2,flags="C_CONTIGUOUS")
        f.argtypes=[i,ctypes.c_uint64,i,u,i,r,i,ctypes.c_int64,i,i,i,r,y];f.restype=ctypes.c_longlong
        for gap in args.gaps:
            sim=np.zeros((REPS,len(donors),len(TOL)),dtype=np.int32)
            stimuli=sorted(set(t["stimulus"] for t in trials))
            st={s:np.zeros(REPS,dtype=np.int32) for s in stimuli}; actual_st={s:0 for s in stimuli}
            proposals=0
            for trial,t in enumerate(trials):
                fs=t["fs"];minimum=max(1,round(gap*fs/1000));g=t["grid"]
                assert len(g)<2 or min(np.diff(g))>=minimum
                mat=np.empty((REPS,len(TOL)),np.int32)
                seed=int(np.random.SeedSequence([SEED,gap,trial]+([] if args.window_ms==200 else [args.window_ms])).generate_state(1,dtype=np.uint64)[0])
                attempts=f(REPS,seed,len(g),g,len(t["pred"]),t["pred"],fs,t["n"]*(fs//200),minimum,args.window_ms*fs//1000,len(TOL),TOL,mat)
                assert attempts>=REPS;proposals+=attempts
                j=donors.index(t["donor"]);sim[:,j,:]+=mat; st[t["stimulus"]]+=mat[:,2]
                actual_st[t["stimulus"]]+=greedy(t["pred"],t["true"],.01)
            out=summarize(observed,sim,donors,counts.sum(axis=1))
            result[str(gap)]={"draws_accepted":len(trials)*REPS,"sweep_proposals":proposals,
                              "tolerances_ms":out,"descriptive_by_stimulus_at_10ms":{
                                  s:{"actual_matches":actual_st[s],"jitter_mean":float(st[s].mean()),
                                     "jitter_95_range":np.quantile(st[s],[.025,.975]).tolist()} for s in stimuli}}
            print(gap,{k:(v["observed_matches"],round(v["jitter_mean_matches"],2),v["upper_p_donor_equal"],v["upper_p_maxT_5_tolerances"])
                       for k,v in out.items()},flush=True)
    doc={"source_sha256":sha(Path(__file__)),"kernel_sha256":sha(src),"loader_sha256":sha(Path(__file__).with_name("verify_sources.py")),
         "replicates_per_null":REPS,"window_ms":args.window_ms,"seed":SEED,"donors":len(donors),"trials":len(trials),
         "predicted":int(counts[:,0].sum()),"observed":int(counts[:,1].sum()),
         "fixed_shift_100ms_matches_10ms":shifted,"source_hashes":meta["input_hashes"],"results_by_refractory_ms":result}
    args.output.write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":main()
