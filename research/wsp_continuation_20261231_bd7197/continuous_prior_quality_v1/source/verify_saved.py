"""Independent saved-record checks; no continuous model import, DP or RNG replay."""
import json,math,os
from fractions import Fraction
from pathlib import Path
import numpy as np
from quality_contract import FAMILIES,PAIRS,LENGTH,METHODS,BANK_METHODS,METRICS,SEED_BASE,SEED_OFFSET,SHAPES,ARTIFACTS,digest,require,call
from frozen_oracles import decode,reference_step,integer_oracle
def verify_saved(root,out,counts):
    arrays={name:np.load(out/(name+".npy"),mmap_mode="r",allow_pickle=False) for name in SHAPES}
    for name,a in arrays.items():
        require(a.shape==SHAPES[name] and a.dtype==np.dtype("<f8") and np.isfinite(a).all(),"saved array domain "+name)
    rows=[json.loads(s) for s in (out/"INPUTS.jsonl").read_text().splitlines()]
    records=[json.loads((out/("record_%03d.json"%i)).read_text()) for i in range(64)]
    index=json.loads((out/"CONTINUOUS_STATE_INDEX.json").read_text())
    require(len(rows)==64 and len(index["states"])==4160 and index["raw_bytes"]==93717504,"complete fixed record/state inventory")
    expected=[(f,p,m,SEED_BASE+g*SEED_OFFSET+p,d) for g,(f,d) in enumerate(FAMILIES) for p in range(PAIRS) for m in (1,-1)]
    errors={k:0. for k in ("baseline_joint","baseline_forecast","baseline_readout","oracle","continuous_readout","continuous_normalization","mirror","metric")}
    def compare(name,a,b,tolerance=1e-12):
        error=float(np.max(np.abs(np.asarray(a)-np.asarray(b))))
        require(math.isfinite(error) and error<=tolerance,"saved comparison "+name)
        errors[name]=max(errors[name],error)
    weights=[call(counts,"reference_weight_decode",decode,root/"weights"/a[0]) for a in ARTIFACTS]
    weights.append(call(counts,"reference_weight_decode",decode,out/"PRIOR_EDIT.npz"))
    from verify_prior import verify_prior
    prior_check=call(counts,"reference_prior_edit",verify_prior,root,out,weights)
    independent_metrics=[]
    continuous_actions=[];offset=0
    previous_states=None
    with (out/"continuous_joint.f64le").open("rb") as handle,(out/"VERIFIER_PROGRESS.jsonl").open("x") as progress:
        for ri,row in enumerate(rows):
            counts["entered"]["saved_record_checks"]+=1
            require(tuple(row[k] for k in ("family","pair","mirror","seed","hazard_denominator"))==expected[ri],"input order")
            require(all(records[ri][k]==row[k] for k in ("family","pair","mirror","seed")),"record identity")
            require(all(len(row[k])==64 and all(type(x) is int and x in (-1,1) for x in row[k]) for k in ("observations","latent_truth")),"input sign vectors")
            require(np.array_equal(arrays["baseline_log_joint"][2,ri,0],np.asarray(prior_check["actual_initial_log_joint"])),"prior initial probe equals every flow")
            if ri%2:
                require(all(row[k]==[-x for x in rows[ri-1][k]] for k in ("observations","latent_truth")),"complete mirror input")
                compare("mirror",arrays["baseline_log_joint"][:,ri],arrays["baseline_log_joint"][:,ri-1,:,:,::-1])
                compare("mirror",arrays["baseline_forecast"][:,ri]+arrays["baseline_forecast"][:,ri-1],1.)
                compare("mirror",arrays["continuous_forecast"][ri]+arrays["continuous_forecast"][ri-1],1.,2e-12)
            this_states=[]
            for t in range(65):
                counts["entered"]["saved_continuous_state_checks"]+=1
                n=2 if t==0 else 2*t*(t+1);raw=handle.read(8*n)
                desc=index["states"][65*ri+t]
                require(desc=={"row":ri,"cursor":t,"offset":offset,"bytes":len(raw),"sha256":digest(raw)} and len(raw)==8*n,"full saved state binding")
                mass=np.frombuffer(raw,dtype="<f8")
                require(np.isfinite(mass).all() and np.all(mass>=0),"continuous saved mass")
                total=math.fsum(float(x) for x in mass)
                compare("continuous_normalization",total,1.)
                if not t:compare("continuous_readout",mass,[.5,.5],0.)
                else:
                    half=n//2;plus=math.fsum(float(x) for x in mass[half:]);minus=math.fsum(float(x) for x in mass[:half])
                    compare("continuous_readout",arrays["continuous_outputs"][ri,t-1],[plus,minus],0.)
                    compare("continuous_readout",arrays["continuous_summary"][ri,t-1,0],plus,2e-12)
                    compare("continuous_normalization",arrays["continuous_summary"][ri,t-1,6],total,0.)
                if ri%2:compare("mirror",mass.reshape(2,-1),previous_states[t].reshape(2,-1)[::-1],2e-12)
                this_states.append(mass.copy());offset+=len(raw)
                counts["completed"]["saved_continuous_state_checks"]+=1
            if not ri%2:previous_states=this_states
            masses=(1,1);exact=[]
            compare("oracle",arrays["oracle_posterior"][ri,0],.5,0.)
            for t,x in enumerate(row["observations"]):
                f,q,masses=call(counts,"reference_oracle_step",integer_oracle,masses,x,t,row["hazard_denominator"])
                compare("oracle",arrays["oracle_forecast"][ri,t],float(f),0.)
                compare("oracle",arrays["oracle_posterior"][ri,t+1],float(q),0.)
                exact.append(q)
            require(records[ri]["oracle_terminal_fraction"]==[str(q.numerator),str(q.denominator)],"oracle final Fraction")
            for mi,w in enumerate(weights):
                j=w["prior"]/w["prior"].sum()
                compare("baseline_joint",np.exp(arrays["baseline_log_joint"][mi,ri,0]),j)
                for t,x in enumerate(row["observations"]):
                    f,j=call(counts,"reference_baseline_step",reference_step,w,j,x,t)
                    compare("baseline_joint",np.exp(arrays["baseline_log_joint"][mi,ri,t+1]),j)
                    compare("baseline_forecast",arrays["baseline_forecast"][mi,ri,t],f)
                    compare("baseline_readout",arrays["baseline_outputs"][mi,ri,t],w["readout"]@j.ravel())
            metric_reference={}
            require(set(records[ri]["metrics"])==set(METHODS),"fixed methods")
            for method in METHODS:
                counts["entered"]["reference_metric_streams"]+=1
                columns={k:[] for k in METRICS if k!="terminal_accuracy"}
                zeros={"observation":0,"latent":0}
                for t,(x,y) in enumerate(zip(row["observations"],row["latent_truth"])):
                    if method in BANK_METHODS:
                        mi=METHODS.index(method)-1
                        f=float(arrays["baseline_forecast"][mi,ri,t]);p,m=map(float,arrays["baseline_outputs"][mi,ri,t])
                        target_prob=math.fsum(math.exp(float(v)) for v in arrays["baseline_log_joint"][mi,ri,t+1,:,0 if y==1 else 1])
                    elif method==METHODS[0]:
                        f=float(arrays["continuous_forecast"][ri,t]);p,m=map(float,arrays["continuous_outputs"][ri,t]);target_prob=p if y==1 else m
                    elif method=="last_observation":
                        f=.5 if t==0 else float(row["observations"][t-1]==1);p=float(x==1);m=1-p;target_prob=p if y==1 else m
                        compare("metric",arrays["last_forecast"][ri,t],f,0.)
                        compare("metric",arrays["last_posterior"][ri,t],p,0.)
                    else:
                        f=float(arrays["oracle_forecast"][ri,t]);p=float(exact[t]);m=float(1-exact[t]);target_prob=p if y==1 else m
                    require(0<=f<=1 and all(math.isfinite(v) for v in (p,m)) and min(p,m)>=-1e-12 and max(p,m)<=1+1e-12 and abs(p+m-1)<=1e-12,"raw probability domains")
                    fp=f if x==1 else 1-f
                    for target,prob in (("observation",fp),("latent",target_prob)):
                        if prob==0:zeros[target]+=1
                        else:
                            require(prob>0,"positive true probability")
                            columns[target+"_nll"].append(-math.log(prob))
                    columns["observation_brier"].append((f-int(x==1))**2)
                    columns["latent_brier"].append((p-int(y==1))**2)
                    action=exact[t]>Fraction(1,2) if method=="oracle" else p>m
                    columns["latent_accuracy"].append(int(action==(y==1)))
                values={k:(None if k.endswith("_nll") and zeros[k[:-4]] else math.fsum(v)/64) for k,v in columns.items()}
                values["terminal_accuracy"]=int(action==(row["latent_truth"][-1]==1))
                saved=records[ri]["metrics"][method]
                require(saved["zero_probability_events"]==zeros and set(saved["values"])==set(METRICS),"NLL extended-real accounting")
                for key,value in values.items():
                    if value is None:require(saved["values"][key] is None,"explicit infinite NLL")
                    else:compare("metric",saved["values"][key],value,1e-10)
                metric_reference[method]=values
                counts["completed"]["reference_metric_streams"]+=1
            independent_metrics.append(metric_reference)
            counts["completed"]["saved_record_checks"]+=1
            progress.write(json.dumps({"completed_rows":ri+1,"counts":counts,"maximum_absolute_errors":errors},sort_keys=True,allow_nan=False)+"\n")
            progress.flush();os.fsync(progress.fileno())
        require(handle.read(1)==b"" and offset==93717504,"exact continuous EOF")
    means={}
    for g,(family,_) in enumerate(FAMILIES):
        current=independent_metrics[g*32:(g+1)*32]
        means[family]={method:{key:(None if any(r[method][key] is None for r in current) else math.fsum(r[method][key] for r in current)/32) for key in METRICS} for method in METHODS}
    return {"schema":"hepta.continuous-prior.saved-record-check.v1","accepted":True,"flows":64,"independent_seed_pairs":32,"supplied_observations":4096,"continuous_saved_states":4160,"continuous_joint_raw_bytes":93717504,"prior_edit_check":prior_check,"maximum_absolute_errors":errors,"independent_family_means":means,"continuous_actor_imports":0,"continuous_filter_reexecutions":0,"RNG_replays":0,"continuous_exact_64_step_reference_claimed":False,"continuous_Beta_tables_or_parameter_covariances_independently_recomputed":False,"scope":"All saved states checked for identity/finite/nonnegative/mass/strict readout/mirror. Full64 ideal continuous recursion error not bounded. Baselines use the unchanged probability-domain reference; true-law oracle uses unchanged exact integer reference."}
