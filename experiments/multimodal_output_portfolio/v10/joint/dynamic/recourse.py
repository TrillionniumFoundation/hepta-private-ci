"""Run and reconcile the paired finite-scenario decision experiment."""
from bellman import (np,g,A,B,INITIAL,CAP,INCREMENT,PAIRING,bank,deliver,inputs)
from symmetry import (Path,sys,json,os,load,save,validate,read_checkpoint,refit,name,
                      CLOCKS,SEEDS,ETA,AGE,PRICE,evaluate,compare)
from spend import planner


def matched_pairs(actors,seed):
    rng=np.random.default_rng(seed)
    pairs=[]
    for actor in np.unique(actors):
        indices=np.flatnonzero(actors==actor)
        if len(indices)%2:
            raise ValueError("even group size required")
        pairs.append(rng.permutation(indices).reshape(-1,2))
    assert np.array_equal(np.sort(np.vstack(pairs).ravel()),np.arange(len(actors)))
    return pairs


def summarize(results):
    counts=results["calls"]
    timing=results["timing"]
    n=int(counts[0].sum())
    served=n//2
    mac=counts@(INITIAL+INCREMENT)
    assert np.all(mac<=n*CAP)
    return dict(n=n,counts=counts.tolist(),total_mac=mac.tolist(),mean_mac=(mac/n).tolist(),
                planning_us=(timing[:,0]/n/1000).tolist(),end_to_end_us=(timing[:,1]/n/1000).tolist(),
                planning_ns=timing[:,0].tolist(),end_to_end_ns=timing[:,1].tolist(),
                changed_first=results["first"],changed_last=results["last"],changed_pairs=results["paired"],
                better=results["better"],worse=results["worse"],max_error=results["max_error"],
                continuation_premium=results["premium"]/served,first_gain=results["gain"]/served,
                predicted_switches=results["predicted"])


def new_counts():
    return dict(calls=np.zeros((2,len(A)),int),timing=np.zeros((2,2),np.int64),
                first=0,last=0,paired=0,better=0,worse=0,max_error=0.,premium=0.,gain=0.,predicted=0)


def run_one(row,p,prep,memory,strict):
    actors,words,_,a,v=row
    words=np.array(words)
    groups=[matched_pairs(actors,seed) for seed in PAIRING]
    # Scoring table is independent of deployment. deliver() accepts only the prefix, model and cap.
    _,x,y=g.packet(row)
    loss,_,_,stage=evaluate(p,prep,"event","feedback",inputs(prep,x),y)
    results=new_counts()
    sample=[]
    order=0
    for pairing in groups:
        per=[]
        for pairs in pairing:
            group=[]
            for ix in pairs:
                data=words[ix],a[ix,:20],v[ix,:5]
                executed={}
                for use in ([True,False] if order%2 else [False,True]):
                    executed[use]=deliver(p,prep,memory,*data,use,strict)
                order+=1
                candidate=executed[True]
                baseline=executed[False]
                actual=[]
                unpriced=[]
                for j,(out,paths,mac,stats) in enumerate((candidate,baseline)):
                    e=g.errors(out,[yy[ix] for yy in y],prep["variance"],True)[0]
                    expect=stage[ix[:,None],AGE[paths],np.arange(4)]
                    results["max_error"]=max(results["max_error"],float(abs(e-expect).max()))
                    assert results["max_error"]<1.e-10
                    quality=np.exp(-e)
                    raw=1.-.15*quality.sum(1)-.4*quality.prod(1)
                    paid=raw+PRICE*(mac-INITIAL)
                    assert abs(paid-loss[ix,paths]).max()<1.e-10
                    actual.append(np.exp(ETA*paid).mean())
                    unpriced.append(np.exp(ETA*raw).mean())
                    results["calls"][j]+=np.bincount(paths,minlength=len(A))
                    results["timing"][j,0]+=stats["planning_ns"]
                    results["timing"][j,1]+=stats["wall_ns"]
                if strict:
                    assert candidate[2].sum()==baseline[2].sum()
                assert candidate[3]["reserved"]==baseline[3]["reserved"]
                late,early=candidate[1],baseline[1]
                changed=int(np.sum(A[late]!=A[early]))
                results["first"]+=changed
                results["last"]+=int(np.sum(B[late]!=B[early]))
                results["premium"]+=candidate[3]["premium"]
                results["gain"]+=candidate[3]["choice_gain"]
                results["predicted"]+=int(candidate[3]["choice_gain"]>5.e-14)
                if changed:
                    results["paired"]+=1
                    results["better"]+=int(actual[0]<actual[1]-1.e-12)
                    results["worse"]+=int(actual[0]>actual[1]+1.e-12)
                else:
                    assert np.array_equal(late,early)
                group.append([*actual,*unpriced])
            per.append(np.mean(group,axis=0))
        sample.append(per)
    matrix=np.array(sample)
    rec=summarize(results)
    rec["ce"]=(np.log(matrix.mean((0,1)))/ETA).tolist()
    rec["by_pairing"]=(np.log(matrix.mean(1))/ETA).tolist()
    return matrix,rec


def aggregate(matrices,runs,strict):
    matrix=np.mean(matrices,axis=(0,1))
    n=len(matrix)
    draw=np.random.default_rng(412513).integers(n,size=(9999,n))
    tests={"primary":compare(matrix[:,0],matrix[:,1],draw),"no_price":compare(matrix[:,2],matrix[:,3],draw)}
    for clock in CLOCKS:
        subset=np.array([k.startswith(clock+"-") for k in runs])
        avg=np.mean(np.array(matrices)[subset],axis=(0,1))
        tests[clock]=compare(avg[:,0],avg[:,1],draw)
    for j,seed in enumerate(PAIRING):
        avg=np.mean(np.array(matrices)[:,j],axis=0)
        tests[str(seed)]=compare(avg[:,0],avg[:,1],draw)
    records=list(runs.values())
    total=sum(r["n"] for r in records)
    mac=np.sum([r["total_mac"] for r in records],axis=0)
    if strict:
        assert mac[0]==mac[1]
    counts=np.sum([r["counts"] for r in records],axis=0)
    timing=np.sum([r["end_to_end_ns"] for r in records],axis=0)/total/1000
    planning=np.sum([r["planning_ns"] for r in records],axis=0)/total/1000
    sums={k:sum(r[k] for r in records) for k in ("changed_first","changed_last","changed_pairs",
                                                  "better","worse","predicted_switches")}
    return dict(tests=tests,runs=runs,total=total,mac=mac.tolist(),mean_mac=(mac/total).tolist(),
                counts=counts.tolist(),planning_us=planning.tolist(),end_to_end_us=timing.tolist(),
                continuation_premium=float(np.mean([r["continuation_premium"] for r in records])),
                first_gain=float(np.mean([r["first_gain"] for r in records])),**sums)


def main(cache,extra,folder,dataset):
    validate(folder)
    train,dev,reference,additional=load(cache,extra)
    row={"reference":reference,"additional":additional}[dataset]
    previous=json.loads((folder/"symmetry.json").read_text())
    budget=json.loads((folder/"budget.json").read_text())
    models={}
    digests={}
    for owner in CLOCKS:
        for seed in SEEDS:
            key=name(owner,"event",seed,ETA)
            p,prep,kind,_=read_checkpoint(folder/owner/("model-"+key+".npz"))
            refits,meta=refit(p,prep,train,dev)
            for clock in CLOCKS:
                assert meta[clock]["digest"]==previous["fit"][key][clock]["digest"]
            policy,description=planner(p,prep,train,dev)
            assert description["digest"]==budget["fit"][key]["digest"]
            memory=bank(refits,prep,policy,train)
            digests[key]=g.hash_model(memory)
            models[key]=refits["feedback"],prep,memory
    report={"digests":digests}
    for strict in (True,False):
        matrices=[]
        runs={}
        for key,params in models.items():
            data,stats=run_one(row,*params,strict)
            matrices.append(data)
            runs[key]=stats
            print(dataset,strict,key,stats["changed_pairs"],flush=True)
        tag="equal" if strict else "limit"
        report[tag]=aggregate(matrices,runs,strict)
        print(tag,report[tag]["tests"]["primary"],flush=True)
        save(folder/("bellman_"+dataset+".json"),report)


if __name__=="__main__":
    os.umask(0o077)
    main(*[Path(a).resolve() for a in sys.argv[1:4]],sys.argv[4])
