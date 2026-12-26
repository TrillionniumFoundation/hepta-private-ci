"""Scoring starts after the last sealed plan. Nominal physics is evaluation only."""
import multiprocessing as mp
from collections import defaultdict
from policy import (HERE, BASE, MODEL, OWN, CTX, np, F, initialize, fit, example,
                    context, NVAR, BASE_NAMES, NAMES, json, time, sha256, Counter,
                    worlds, orbit, plan, likelihoods, codec)
from edits import leaf
from experiment import E6

TRAIN, TEST, BOOT=4928857231,4928857232,4928857233
PIN="9b3692d0f83ec9962b99e84ed8b35161ffb97298e5d44a1ba9793f10f68c7316"
MAIN=("one_bias","direct","whole")
TOL=1.e-11


def hash_file(p):
    return sha256(p.read_bytes()).hexdigest()


def compare_oracle(rec, law, table):
    public=list(orbit(rec["p"],rec["stress"]))
    oracles=[CTX.Oracle(q,law,MODEL["confusion"]) for q in public]
    count=0
    for a, histories in zip(rec["arrays"],rec["paths"]):
        for row,(j,path) in zip(a,histories,strict=True):
            _,fee,prob,posterior=leaf(public[j],path,oracles[j])
            y=table[int(row[1])]
            assert row[0]==j and abs(row[4]-float(fee))<2.e-13
            assert abs(float(prob)-row[2]*y[0])<2.e-12
            assert abs(float(posterior)-y[1])<2.e-12
            count+=1
    return count


def join(records,law):
    panels=[[],[],[]]
    checks=0
    for i,rec in enumerate(records):
        values=likelihoods(law,rec["p"],rec["keys"])
        if rec["paths"] is not None:
            checks+=compare_oracle(rec,law,values)
        for a,parts in zip(rec["arrays"],panels,strict=True):
            key=a[:,1].astype(int)
            mass=a[:,2]*values[key,0]
            v=a[:,0].astype(int)
            z=np.bincount(v,mass,minlength=NVAR)
            assert abs(z-1).max()<1.e-10
            parts.append(np.column_stack((i*NVAR+v,mass/z[v],a[:,3:5],
                                         values[key,1],a[:,5:])))
    return tuple(np.vstack(part) for part in panels),checks


def cvar(loss,mass):
    # Mixture, worst 5% including a fractional boundary atom.
    order=np.argsort(-loss)
    prior=np.cumsum(mass[order])-mass[order]
    share=np.minimum(mass[order],np.maximum(0.,.05-prior))
    assert abs(share.sum()-.05)<2.e-12
    return float((share@loss[order])*20)


def measure(panel,prob,n):
    i=panel[:,0].astype(int)
    m,calls,fee,target=panel[:,1:5].T
    positive=prob>.5
    success=np.where(positive,target,1-target)
    reward=2*success-1-fee
    weights=m/(n*NVAR)
    assert abs(weights.sum()-1)<1.e-12 and min(weights)>=0
    world_mean=np.bincount(i,m*reward,minlength=n*NVAR)
    world_calls=np.bincount(i,m*calls,minlength=n*NVAR)
    loss=np.r_[1+fee,-1+fee]
    dist=np.r_[m*(1-success),m*success]
    risk=cvar(loss,dist/(n*NVAR))
    mismatch=(positive!=(target>.5)) & (target!=.5)
    result=dict(mean=float(weights@reward),calls=float(weights@calls),
                CVaR95=risk,fee=float(weights@fee),submit=1.,
                accuracy=float(weights@success),class1=float(weights@positive),
                brier=float(weights@(target*(1-prob)**2+(1-target)*prob**2)),
                excess_brier=float(weights@((prob-target)**2)),
                suboptimal_direction=float(weights@mismatch))
    result["J"]=result["mean"]-risk/4-result["calls"]/100
    assert abs(result["mean"]-(2*result["accuracy"]-1-result["fee"]))<1.e-12
    return result,(world_mean,world_calls,loss,dist,np.tile(i//NVAR,2))


def draw_metrics(aux,truth,boot):
    n=boot.shape[1]
    mu,calls,loss,dist,cluster=aux
    values,ix=np.unique(-loss,return_inverse=True)
    weights=np.zeros((n,len(values)))
    np.add.at(weights,(cluster,ix),dist/NVAR)
    assert abs(weights.sum(1)-1).max()<1.e-12
    grouped=(mu-.01*calls).reshape(n,NVAR).mean(1)
    def evaluate(w):
        filled=np.minimum(.05,np.cumsum(w@weights,axis=1))
        tail=filled[:,-1]*values[-1] + filled[:,:-1]@(values[:-1]-values[1:])
        return w@grouped+5*tail
    assert abs(evaluate(np.full((1,n),1/n))[0]-truth["J"])<1.e-11
    return np.concatenate([evaluate(w) for w in np.array_split(boot,16)])


def summarize(parts,ids,boot):
    first,whole,whole_grad=parts
    target=first[:,4]
    base=first[:,5]
    n=boot.shape[1]
    meta={}
    preds={key:(first,first[:,5+i]) for i,key in enumerate(BASE_NAMES)}
    preds.update(clock_only=(whole,whole[:,5]),whole=(whole,whole[:,6]),
                 whole_grad=(whole_grad,whole_grad[:,6]))
    assert tuple(preds)==NAMES
    valid=first[:,1]>0
    post_both=np.minimum(target,ids)>.5
    post_neither=np.maximum(target,ids)<.5
    wrong_both=((base>.5)&post_neither)|((base<=.5)&post_both)
    # Evaluation-only oracles preserve the observation tree and always submit.
    preds["privileged_same_direction"]=(first,np.where(wrong_both,1-base,base))
    preds["privileged_law"]=(first,target)
    for name,(panel,pred) in preds.items():
        metrics,aux=measure(panel,pred,n)
        if name=="e6":
            ref=metrics
            old=aux
            reference_draw=draw_metrics(old,ref,boot)
        delta={k:float(metrics[k]-ref[k]) for k in metrics}
        item=dict(metrics=metrics,delta=delta,
            hard_pass=bool(delta["mean"]>=-TOL and delta["calls"]<=TOL and
                     delta["CVaR95"]<=TOL and delta["J"]>TOL),
            variant_mean_drop=int(np.sum(aux[0]<old[0]-TOL)),
            variant_mean_gain=int(np.sum(aux[0]>old[0]+TOL)),
            variant_calls_up=int(np.sum(aux[1]>old[1]+TOL)))
        if panel is first:
            flip=(pred>.5)!=(base>.5)
            mass=panel[:,1]/(n*NVAR)
            item.update(flip_mass=float(mass@flip),
                beneficial_mass=float(mass@(flip & ((base-.5)*(target-.5)<0))),
                harmful_mass=float(mass@(flip & ((base-.5)*(target-.5)>0))))
        if name in MAIN:
            item["paired_95_J"]=np.quantile(draw_metrics(aux,metrics,boot)-reference_draw,
                                             [.025,.975]).tolist()
        meta[name]=item
    for alias,key in (("one_bias","two_channels"),("half_gap","e6"),("common","e6")):
        assert all(meta[alias]["metrics"][k]==meta[key]["metrics"][k]
                   for k in ("mean","CVaR95","calls","accuracy","J"))
    # The difference in Brier risk is label-independent even for unknown CTMC.
    first_bias=first[:,5+BASE_NAMES.index("one_bias")]
    den=first[:,1]/(n*NVAR)
    increase=(first_bias-target)**2-(base-target)**2
    clusters=np.bincount(first[:,0].astype(int)//NVAR,den*n*increase,minlength=n)
    assert np.max(clusters)<1.e-12
    z=first[:,5+BASE_NAMES.index("raw_mean")]
    variance_drop=np.sum(den*((base-z)**2-(first_bias-z)**2))
    assert abs(variance_drop+meta["one_bias"]["delta"]["brier"])<2.e-12
    side=lambda mask:dict(mass=float(den@mask),benefit_if_flipped=float(
        den@(mask*(np.where(base>.5,1.,-1.)*(1.-2*target))*2)))
    right_both=((base>.5)&post_both)|((base<=.5)&post_neither)
    partition=dict(wrong_both=side(wrong_both),right_both=side(right_both),
                    disagree=side(~(wrong_both|right_both)))
    assert abs(sum(v["mass"] for v in partition.values())-1)<1.e-12
    channels={}
    for direction in (0,1):
        mask=(base>.5)==bool(direction)
        channels[str(direction)]=dict(mass=float(den@mask),
            wrong_both=float(den@(mask&wrong_both)),
            oracle_wrong=float(den@(mask&((base-.5)*(target-.5)<0))),
            oracle_mean_regret=float(den@(2*mask*np.maximum(
                np.where(base>.5,1.,-1.)*(1.-2*target),0.))))
    return dict(methods=meta,partition=partition,by_submission=channels,
                variance_drop=float(variance_drop),
                worst_cluster_brier_change=float(np.max(clusters)))


def one_word_limit(design,panel,other):
    # Necessary condition for no individually harmful flips on either law.
    x=design[:,:49]
    z=design[:,49]
    y=panel[:,4]
    u=other[:,4]
    old=panel[:,5]
    mass=(panel[:,1]>0)|(other[:,1]>0)
    assert np.array_equal(old>.5,z>0)
    direction=np.where(old>.5,1.,-1.)
    both=(direction*(y-.5)<-1.e-12)&(direction*(u-.5)<-1.e-12)&mass
    forbid=((direction*(y-.5)>1.e-12)|(direction*(u-.5)>1.e-12))&mass
    gap=np.abs(z)
    eps=1.e-10
    valid=[]
    left=[]
    for j in range(49):
        a=x[:,j]*direction
        lo=max(-.625,float(np.max((-gap[forbid&(a>0)]-eps)/a[forbid&(a>0)],initial=-.625)))
        hi=min(.625,float(np.min((-gap[forbid&(a<0)]-eps)/a[forbid&(a<0)],initial=.625)))
        assert lo<=0<=hi
        margin=gap[both]+np.minimum(lo*a[both],hi*a[both])
        value=float(np.min(margin,initial=1.))
        left.append(value)
        if value<=eps:
            valid.append(j)
    return dict(rows=len(panel),beneficial=int(both.sum()),forbidden=int(forbid.sum()),
                unresolved_coordinates=valid,min_residual_margin=min(left),
                min_posterior_distance=float(min(np.min(abs(y[mass]-.5)),np.min(abs(u[mass]-.5)))),
                any_tied=bool(np.any(mass&~(both|forbid))))


def run(smoke=False):
    pins={f:hash_file(HERE/f) for f in ("PROTOCOL.md","policy.py","assessment.py",
          "../innovation_e6/edits.py","../neuron_evidence/experiment.py",
          "../neuron_evidence/pinned.sha256")}
    assert pins["PROTOCOL.md"]==PIN
    nfit,n,reps=(3,5,32) if smoke else (64,256,1024)
    train=worlds.sample(39737 if smoke else TRAIN,nfit,'act_fit')
    test=worlds.sample(39738 if smoke else TEST,n,'act_confirm')
    ids={sha256(context.canonical({k:q[k] for k in worlds.DOMAIN}).encode()).hexdigest()
         for p in train+test for q in orbit(p,False)}
    assert len(ids)==NVAR*(n+nfit)
    start=time.monotonic()
    with mp.get_context("fork").Pool(2) as pool:
        examples=pool.map(example,[(p,f) for p in train for f in (False,True)])
    params,info=fit(examples)
    compiled=time.monotonic()
    with mp.get_context("fork").Pool(2,initializer=initialize,initargs=(params,)) as pool:
        plans={name:pool.map(plan,[(i,p,flag) for i,p in enumerate(test)])
               for name,flag in (("iid",False),("stress",True))}
    receipts=[info[name]["receipt"] for name in ("direct","gradient")]
    plan_hashes={k:sha256(codec.canonical([r["sha"] for r in v])).hexdigest()
                 for k,v in plans.items()}
    frozen=sha256(codec.canonical([pins,receipts,plan_hashes])).hexdigest()
    print("Sealed",frozen,file=sys.stderr,flush=True)
    sealed=time.monotonic()
    # No further planning after this point.
    second=context.load_independent(codec.decode(E6)["nominal_raw"],31)
    boot=np.random.default_rng(BOOT).multinomial(n,np.full(n,1/n),size=reps)/n
    panels={}
    for key,records in plans.items():
        counts=sum((r["counts"] for r in records), Counter())
        counts["largest_step_micro"]=max(r["counts"]["largest_step_micro"] for r in records)
        parts,k1=join(records,OWN)
        others,k2=join(records,second)
        assert np.max(abs(parts[0][:,4]-parts[0][:,5+BASE_NAMES.index("bank")]))<1.e-11
        assert np.array_equal(parts[0][:,5:],others[0][:,5:])
        design=np.vstack([r["design"] for r in records])
        panels[key]=dict(counts=counts,oracle_path_checks=k1+k2,
             learned=summarize(parts,others[0][:,4],boot),
             independent=summarize(others,parts[0][:,4],boot),
             posthoc_single_word=one_word_limit(design,parts[0],others[0]))
    all_design=np.vstack([r["design"] for group in plans.values() for r in group])
    same=[]; alt=[]
    for records in plans.values():
        same.append(join(records,OWN)[0][0])
        alt.append(join(records,second)[0][0])
    joint=one_word_limit(all_design,np.vstack(same),np.vstack(alt))
    return dict(source_pins=pins,fit=info,fit_clusters=nfit,clusters_per_panel=n,
            nuisance_variants=NVAR,resamples=reps,sealed=frozen,plan_hashes=plan_hashes,
            panels=panels,posthoc_joint_one_word=joint,
            elapsed_s=dict(fit=round(compiled-start,3),plan=round(sealed-compiled,3),
                           evaluate=round(time.monotonic()-sealed,3)))


if __name__=="__main__":
    import sys
    print(json.dumps(run("--smoke" in sys.argv),indent=1,allow_nan=False))
