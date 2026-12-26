"""Evaluate models with identical feasible ordered-pair counts and linear MAC totals."""
from run import (np,g,sys,json,load,validate,read_checkpoint,name,save,execute,Path,os,
                 A,B,ETA,SEEDS,MODES,COEFF,CLOCKS,MAC,PRICE,BASE,AGE,inputs,evaluate,permuted)
from assignment import BALANCED,allocate,execute_quota


def reserve(folder,dev):
    ids,w,_,a,v=dev
    assert min(ids)>=48 and max(ids)<64
    counts=np.zeros(len(A),int)
    for seed in SEEDS:
        key=name("feedback","event",seed,ETA)
        p,prep,mode,_=read_checkpoint(folder/"feedback"/("model-"+key+".npz"))
        choices=execute(p,prep,mode,"feedback",w,a[:,:20],v[:,:5])[1]
        counts+=np.bincount(choices,minlength=len(A))
    assert counts.sum()==len(ids)*len(SEEDS)
    return counts


def plan_groups(actors,weights):
    # The evaluator creates same-speaker batches. Content and actor IDs never index quotas.
    rng=np.random.default_rng(412513)
    groups=[rng.permutation(np.flatnonzero(actors==i)) for i in np.unique(actors)]
    quotas=[allocate(len(block),weights) for block in groups]
    sizes,counts=np.unique(list(map(len,groups)),return_counts=True)
    usage={str(n):dict(batches=int(k),quota=allocate(int(n),weights).tolist(),
                mac=int(allocate(int(n),weights)@MAC)) for n,k in zip(sizes,counts,strict=True)}
    return groups,quotas,usage


def batch(p,prep,mode,clock,prefix,groups,quotas):
    words,a,v=prefix
    ans=[np.empty((len(words),d),float) for d in g.WIDTH]
    chosen=np.zeros(len(words),int)
    mac=np.zeros(len(words),int)
    bound=0.
    ns=0
    for q,ix in zip(quotas,groups,strict=True):
        result,paths,cost,gap,time=execute_quota(p,prep,mode,clock,words[ix],a[ix],v[ix],q)
        for predictions,values in zip(ans,result,strict=True):
            predictions[ix]=values
        chosen[ix]=paths
        mac[ix]=cost
        bound=max(bound,gap)
        ns+=time
    return ans,chosen,mac,bound,ns


def study(folder,row,weights):
    actors,w,_,a,v=row
    prefix=np.array(w),a[:,:20],v[:,:5]
    groups,quotas,usage=plan_groups(actors,weights)
    raw=g.packet(row)
    count=len(groups)
    draws=np.random.default_rng(412513).integers(count,size=(9999,count))
    aggregate={}
    table={}
    tests={}
    run={}
    for clock in CLOCKS:
        for mode in MODES:
            for eta in COEFF:
                label=f"{clock}-{mode}-{eta}"
                across=[]
                for seed in SEEDS:
                    key=name(clock,mode,seed,eta)
                    p,prep,kind,_=read_checkpoint(folder/clock/("model-"+key+".npz"))
                    out,paths,mac,dual,ns=batch(p,prep,mode,clock,prefix,groups,quotas)
                    loss,_,_,stage=evaluate(p,prep,mode,clock,inputs(prep,raw[1]),raw[2])
                    e=g.errors(out,raw[2],prep["variance"],True)[0]
                    exp=stage[np.arange(len(w))[:,None],AGE[paths],np.arange(4)]
                    gap=float(abs(e-exp).max())
                    assert gap<1.e-10
                    quality=np.exp(-e)
                    unpaid=1.-.15*quality.sum(1)-.4*quality.prod(1)
                    total=unpaid+PRICE*(mac-BASE)
                    np.testing.assert_allclose(total,loss[np.arange(len(w)),paths],atol=1.e-10,rtol=0.)
                    moment=np.exp(ETA*loss)
                    matrix=[]
                    for ix in groups:
                        matrix.append([np.exp(ETA*total[ix]).mean(),permuted(moment[ix],paths[ix],True),
                            permuted(moment[ix],paths[ix],False),np.exp(ETA*unpaid[ix]).mean(),
                            mac[ix].mean(),*e[ix].mean(0)])
                    matrix=np.array(matrix)
                    across.append(matrix)
                    run[key]=dict(ce=float(np.log(matrix[:,0].mean())/ETA),dual=dual,max_error=gap,
                                  ns=ns,total_mac=int(mac.sum()))
                agg=aggregate[label]=np.mean(across,axis=0)
                av=agg.mean(0)
                table[label]=dict(ce=(np.log(av[:4])/ETA).tolist(),mac=float(av[4]),error=av[5:].tolist())
    assert len({r["total_mac"] for r in run.values()})==1
    def compare(label,a,b):
        delta=np.log(a[draws].mean(1)/b[draws].mean(1))/ETA
        tests[label]=dict(delta=float(np.log(a.mean()/b.mean())/ETA),
                   ci=np.quantile(delta,[.025,.975]).tolist(),wins=int((a<b).sum()))
    for label,agg in aggregate.items():
        compare(label+"_vs_last_matched",agg[:,0],agg[:,1])
        compare(label+"_vs_all_matched",agg[:,0],agg[:,2])
        clock,mode,eta=label.split("-")
        if clock=="feedback":
            compare(label+"_vs_committed",agg[:,0],aggregate["committed-"+mode+"-"+eta][:,0])
        if mode=="event":
            for alt in ("linear","smooth"):
                compare(label+"_vs_"+alt,agg[:,0],aggregate[clock+"-"+alt+"-"+eta][:,0])
        if eta=="1.5":
            compare(label+"_vs_neutral",agg[:,0],aggregate[clock+"-"+mode+"-0.0"][:,0])
    return dict(n=len(actors),actors=count,usage=usage,summary=table,runs=run,tests=tests)


def main(cache,extra,folder):
    validate(folder)
    samples=load(cache,extra)
    weights={"dev":reserve(folder,samples[1]),"balanced":BALANCED}
    save(folder/"quotas.json",{k:v.tolist() for k,v in weights.items()})
    print("weights",weights,flush=True)
    for dataset,row in zip(("reference","additional"),samples[2:],strict=True):
        for key,av in weights.items():
            table=study(folder,row,av)
            save(folder/("quota_"+dataset+"_"+key+".json"),table)
            print(dataset,key,table["usage"],flush=True)
            print({k:v for k,v in table["tests"].items() if k.startswith("feedback-event-1.5")},flush=True)


if __name__=="__main__":
    os.umask(0o077)
    main(*[Path(a).resolve() for a in sys.argv[1:4]])
