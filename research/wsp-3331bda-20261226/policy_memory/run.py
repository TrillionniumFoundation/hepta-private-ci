"""Sealed plans and paired whole-return evaluation for the frozen readout bank."""
from memory import (Bank,fit,pressure,request,flexible,NONE,FAIL,BASE,MODEL,CTX,OWN,
                    PUBLIC,descendants,action,possible,evidence,weight,worlds,likelihoods,
                    Counter,codec,context,sha256,sys,json,np,time,HERE,TRAIN,TEST,BOOT,PIN)
from policy import changed_tree
from experiment import E6
from assessment import cvar,hash_file
from transfer import bootstrap

NAMES=("base","positive","decoder","legacy","single_gate","uniform","analytic","gradient","continuous")
DRAWS=("base","analytic","positive","continuous")
TOL=1.e-11


def plan(p,banks,winner):
    stops={}
    counts=Counter()
    cpu=Counter()
    audit=[]
    def visit(prefix,state,pred,leaves):
        start=time.process_time_ns()
        counts["nodes"]+=1
        q,pos=request(p,pred,leaves,state)
        cpu["request"]+=time.process_time_ns()-start
        if q is None:
            return
        counts["opportunities"]+=1
        counts["random"]+=int(q not in (0,1))
        out={"decoder"}
        if pos:
            out.add("positive")
        accepted={}
        for name,bank in banks.items():
            t=time.process_time_ns()
            ids=bank.choose(p,state,pred,q)
            cpu[name]+=time.process_time_ns()-t
            if ids:
                accepted[name]=ids
                out.add(name)
                counts["accept_"+name]+=1
        t=time.process_time_ns()
        ids=banks["analytic"].choose(p,state,pred,q,winner)
        cpu["single_gate"]+=time.process_time_ns()-t
        if ids:
            accepted["single_gate"]=ids
            out.add("single_gate")
        t=time.process_time_ns()
        if flexible(p,state,pred,q):
            out.add("continuous")
        cpu["continuous"]+=time.process_time_ns()-t
        stops[prefix]=(state["charges"],q,out)
        audit.append((prefix,str(q),sorted(out),accepted))
    base=[]
    t0=time.process_time_ns()
    descendants(p,CTX.initial(p),(),visit,base)
    cpu["baseline_tree"]=time.process_time_ns()-t0-sum(cpu.values())
    keys={}
    leaves=[]
    pure=[]
    traces=[]
    for path,state,y in base:
        seen={}
        for end in range(len(path)):
            record=stops.get(path[:end])
            if record is None:
                continue
            fee,q,allowed=record
            for name in allowed:
                seen.setdefault(name,(end+1,fee,float(q)))
        original=(len(path)+1,state["charges"],y)
        choices=[seen.get(name,original) for name in NAMES]
        assert all(c<=original[0] and f<=original[1] and 0<=q<=1 for c,f,q in choices)
        key=keys.setdefault(evidence(state),len(keys))
        leaves.append([key,weight(p,path),*sum(map(list,choices),[])])
        traces.append(path)
    actor=banks["analytic"].actors[winner]
    t=time.process_time_ns()
    other=[]
    for path,state,rate in changed_tree(p,actor):
        key=keys.setdefault(evidence(state),len(keys))
        pure.append([key,weight(p,path),len(path)+1,state["charges"],int(rate>.5)])
        other.append(path)
    cpu["single_raw"]=time.process_time_ns()-t
    ident=sha256(context.canonical([p,list(keys),traces,other,leaves,pure,audit]).encode()).hexdigest()
    return dict(p=p,keys=list(keys),leaves=leaves,pure=pure,sha=ident,cpu=cpu,counts=counts)


def aggregate(records,law,boot):
    n=len(records)
    allrows=[[],[]]
    for i,record in enumerate(records):
        vals=likelihoods(law,record["p"],record["keys"])
        for j,field in enumerate(("leaves","pure")):
            a=np.asarray(record[field])
            idx=a[:,0].astype(int)
            m=a[:,1]*vals[idx,0]
            assert abs(m.sum()-1)<TOL
            allrows[j].append(np.column_stack((np.full(len(m),i),m/m.sum(),vals[idx,1],a[:,2:])))
    first,second=map(np.vstack,allrows)
    timing=first[:,3:].reshape(len(first),len(NAMES),3)
    reference=timing[:,NAMES.index("decoder")]
    result={}
    draws={}
    for j,key in enumerate((*NAMES,"single_raw")):
        panel=second if key=="single_raw" else first
        ids=panel[:,0].astype(int)
        m,y=panel[:,1:3].T
        w=m/n
        calls,fees,q=panel[:,3:].T if key=="single_raw" else timing[:,j].T
        success=y*q+(1-y)*(1-q)
        mean=np.bincount(ids,m*(2*success-1-fees),minlength=n)
        bycall=np.bincount(ids,m*calls,minlength=n)
        tail=cvar(np.r_[1+fees,-1+fees],np.r_[w*(1-success),w*success])
        stats=dict(mean=float(mean.mean()),accuracy=float(w@success),fee=float(w@fees),
                   calls=float(bycall.mean()),CVaR95=tail,submit=1.,
                   J=float(mean.mean()-tail/4-bycall.mean()/100))
        assert abs(stats["mean"]-(2*stats["accuracy"]-1-stats["fee"]))<1.e-12
        if key=="base":
            ref=stats
            oldmean=mean
            oldcalls=bycall
        delta={k:v-ref[k] for k,v in stats.items()}
        if key in DRAWS:
            draws[key]=bootstrap((mean,bycall,fees,m,success,ids),stats,boot)
        item=dict(metrics=stats,delta=delta,mean_gain=int(np.sum(mean>oldmean+TOL)),
                  mean_drop=int(np.sum(mean<oldmean-TOL)),calls_up=int(np.sum(bycall>oldcalls+TOL)),
                  passes=bool(delta["mean"]>=-TOL and delta["calls"]<=TOL and
                              delta["CVaR95"]<=TOL and delta["J"]>TOL),
                  minimum_world_gain=float(min(mean-oldmean)))
        if panel is first:
            assert item["mean_drop"]==item["calls_up"]==0 and delta["CVaR95"]<=TOL
            diff=(q!=reference[:,2])|(calls!=reference[:,0])|(fees!=reference[:,1])
            item.update(decoder_miss_mass=float(w@diff),decoder_missed_leaves=int(diff.sum()),
                        accelerated_mass=float(w@(calls<timing[:,0,0])),
                        stochastic_mass=float(w@((q>0)&(q<1))))
        result[key]=item
    result["analytic"]["paired_contrasts"]={k:dict(
        delta_J=result["analytic"]["metrics"]["J"]-result[k]["metrics"]["J"],
        paired_95=np.quantile(draws["analytic"]-draws[k],[.025,.975]).tolist())
        for k in DRAWS if k!="analytic"}
    return result


def signature(p):
    return context.canonical({k:p[k] for k in worlds.DOMAIN})


def run(smoke=False):
    files=("PROTOCOL.md","memory.py","run.py","../actuation_e6/policy.py",
           "../actuation_e6/certificate.py","../actuation_e6/sparse_action.py",
           "../actuation_e6/transfer.py","../actuation_e6/assessment.py",
           "../innovation_e6/edits.py","../neuron_evidence/experiment.py")
    pins={k:hash_file(HERE/k) for k in files}
    assert pins["PROTOCOL.md"]==PIN
    start=time.process_time()
    banks={name:Bank(name) for name in ("legacy","uniform","analytic","gradient")}
    winner,fit_log=fit(banks["analytic"],smoke)
    build=time.process_time()
    print("Compiled",winner,round(build-start,2),file=sys.stderr,flush=True)
    n=15 if smoke else 1024
    samples=worlds.sample(912042 if smoke else TEST,n,"policy_memory_eval")
    train=worlds.sample(105396 if smoke else TRAIN,12 if smoke else 512,"policy_memory_fit")
    plans={}
    ids={signature(pressure(x,k)) for x in train for k in ("iid","stress")}
    assert len(ids)==2*len(train)
    for kind in ("iid","stress","mixed"):
        base=samples if kind!="mixed" else samples[:256]
        ps=[pressure(p,kind) for p in base]
        ix={signature(q) for q in ps}
        assert len(ix)==len(ps) and not ids.intersection(ix)
        ids.update(ix)
        plans[kind]=[plan(q,banks,winner) for q in ps]
    hashes={k:sha256(codec.canonical([r["sha"] for r in rs])).hexdigest() for k,rs in plans.items()}
    seal=sha256(codec.canonical([pins,hashes,fit_log,[b.audit["sha"] for b in banks.values()]])).hexdigest()
    print("Sealed",seal,file=sys.stderr,flush=True)
    locked=time.process_time()
    second=context.load_independent(codec.decode(E6)["nominal_raw"],31)
    out={}
    for k,rs in plans.items():
        n=len(rs)
        boot=np.random.default_rng(BOOT).multinomial(n,np.full(n,1./n),size=32 if smoke else 1024)/n
        out[k]=dict(worlds=n,leaves=sum(len(r["leaves"]) for r in rs),standalone_leaves=sum(
                    len(r["pure"]) for r in rs),nodes=sum((r["counts"] for r in rs),Counter()),
                    cpu_ns=sum((r["cpu"] for r in rs),Counter()),
                    learned=aggregate(rs,OWN,boot),independent=aggregate(rs,second,boot))
    return dict(source_pins=pins,public_model=codec.pin(PUBLIC),fit=fit_log,hashes=hashes,
                banks={k:b.audit for k,b in banks.items()},plans=seal,panels=out,
                cpu_secs=dict(build=build-start,plan=locked-build,score=time.process_time()-locked))


if __name__=="__main__":
    print(json.dumps(run("--smoke" in sys.argv),indent=1,allow_nan=False))
