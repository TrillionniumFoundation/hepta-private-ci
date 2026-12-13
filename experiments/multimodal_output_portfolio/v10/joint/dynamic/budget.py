"""Assess shared budget decisions. Labels are available only to this external scorer."""
from spend import np,g,A,B,IND,MAC,BASE,LANE,START,INCREMENT,CAPS,exact,run,planner
from symmetry import (CLOCKS,SEEDS,ETA,AGE,PRICE,Path,sys,os,save,validate,json,load,
                      name,read_checkpoint,refit,evaluate,inputs,compare)


def oracle_moment(moment,first,remaining,strict):
    # An evaluator-only lower bound on loss, with first actions and budget held fixed.
    rows=np.flatnonzero(first)
    values=moment[:,0].copy()
    if len(rows):
        legal=IND[first[rows]]
        scores=moment[rows[:,None],legal]
        best=np.where(legal>=0,scores[:,0:1]-scores,-np.inf)
        chosen,used,gain=exact(best,LANE,remaining,strict)
        values[rows]=scores[np.arange(len(rows)),chosen]
    return values.mean()


def split_eval(row,p,prep,models,plan,cap,strict):
    actors,words,_,a,v=row
    groups=[np.flatnonzero(actors==j) for j in np.unique(actors)]
    order=np.random.default_rng(412513)
    groups=[order.permutation(ix) for ix in groups]
    hist=[]
    counts=np.zeros((3,len(A)),int)
    spent=np.zeros(2,np.int64)
    elapsed=np.zeros(2,np.int64)
    max_gap=np.zeros(2)
    moved=0
    changed_schedule=0
    # Both deployments complete before evaluation of the reference table or any target.
    for ix in groups:
        prefix=np.asarray(words)[ix],a[ix,:20],v[ix,:5]
        history=[]
        for clock in CLOCKS:
            history.append(run(models[clock],prep,plan,clock,*prefix,cap,strict))
        hist.append(history)
    _,x,y=g.packet(row)
    loss,_,_,stage=evaluate(p,prep,"event","feedback",inputs(prep,x),y)
    moment=np.exp(ETA*loss)
    result=[]
    max_error=0.
    for ix,history in zip(groups,hist,strict=True):
        pair=[]
        hidden=[]
        chosen=[]
        macs=[]
        for j,(out,paths,mac,provisional,report) in enumerate(history):
            direct=g.errors(out,[v[ix] for v in y],prep["variance"],True)[0]
            expect=stage[ix[:,None],AGE[paths],np.arange(4)]
            max_error=max(max_error,float(abs(direct-expect).max()))
            assert max_error<1.e-10
            q=np.exp(-direct)
            raw=1.-.15*q.sum(1)-.4*q.prod(1)
            cost=raw+PRICE*(mac-START)
            assert abs(cost-loss[ix,paths]).max()<1.e-10
            pair.append(np.exp(ETA*cost).mean())
            hidden.append(np.exp(ETA*raw).mean())
            chosen.append(paths)
            macs.append(float(mac.mean()))
            counts[j]+=np.bincount(paths,minlength=len(A))
            spent[j]+=mac.sum()
            elapsed+=np.array([report["start_ns"],report["next_ns"]])
            max_gap=np.maximum(max_gap,np.array([report["gap1"],report["gap2"]])/len(ix))
        assert np.array_equal(history[0][3],history[1][3])
        assert np.array_equal(A[chosen[0]],A[chosen[1]])
        assert history[0][4]["remaining"]==history[1][4]["remaining"]
        fixed=history[0][3]
        counts[2]+=np.bincount(fixed,minlength=len(A))
        if strict:
            assert macs[0]==macs[1] and macs[0]==float((START+INCREMENT[fixed]).mean())
        change=int(np.sum(chosen[0]!=chosen[1]))
        moved+=change
        changed_schedule+=int(not np.array_equal(np.sort(chosen[0]),np.sort(chosen[1])))
        oracle=oracle_moment(moment[ix],A[fixed],report["remaining"],strict)
        assert oracle<=min(pair)+1.e-10
        result.append([*pair,oracle,moment[ix,fixed].mean(),*hidden,*macs])
    result=np.array(result)
    rec=dict(ce=(np.log(result.mean(0)[:6])/ETA).tolist(),calls=counts.tolist(),
             moved=moved,schedule_changes=changed_schedule,mac=spent.tolist(),
             elapsed=elapsed.tolist(),dual_gap=max_gap.tolist(),max_error=max_error)
    return result,rec


def summarize(sample,records,cap,n):
    values=np.mean(sample,axis=0)
    size=len(values)
    draws=np.random.default_rng(412513).integers(size,size=(9999,size))
    avg=values.mean(0)
    tests={key:compare(values[:,a],values[:,b],draws) for key,a,b in
           [("feedback",0,1),("no_price",4,5),("provisional",0,3),("gap",0,2)]}
    for owner in CLOCKS:
        mask=np.array([k.startswith(owner+"-") for k in records])
        row=np.mean(np.array(sample)[mask],axis=0)
        tests[owner+"_generator"]=compare(row[:,0],row[:,1],draws)
    rec=list(records.values())
    timings=np.sum([r["elapsed"] for r in rec],axis=0)/(2000.*len(rec)*n)
    schedule=sum(r["schedule_changes"] for r in rec)
    total_mac=np.sum([r["mac"] for r in rec],axis=0)
    return dict(n=n,actors=size,cap=cap,ce=(np.log(avg[:6])/ETA).tolist(),
        actor_mac=avg[6:].tolist(),total_mac=total_mac.tolist(),
        utilization=(total_mac/(n*cap*len(rec))).tolist(),planning_us=timings.tolist(),
        calls=np.sum([r["calls"] for r in rec],axis=0).tolist(),
        changes=sum(r["moved"] for r in rec),schedule_changes=schedule,
        dual_gap=np.max([r["dual_gap"] for r in rec],axis=0).tolist(),
        tests=tests,runs=records)


def main(cache,extra,folder):
    validate(folder)
    train,dev,reference,additional=load(cache,extra)
    previous=json.loads((folder/"symmetry.json").read_text())
    report={"fit":{}}
    bank={}
    for owner in CLOCKS:
        for seed in SEEDS:
            key=name(owner,"event",seed,ETA)
            p,prep,kind,_=read_checkpoint(folder/owner/("model-"+key+".npz"))
            models,meta=refit(p,prep,train,dev)
            for clock in CLOCKS:
                assert meta[clock]["digest"]==previous["fit"][key][clock]["digest"]
            policy,description=planner(p,prep,train,dev)
            report["fit"][key]=description
            bank[key]=(p,prep,models,policy)
    for dataset,row in (("additional",additional),("reference",reference)):
        report[dataset]={}
        for cap in CAPS:
            for strict in (True,False):
                records={}
                samples=[]
                for key,args in bank.items():
                    matrix,stats=split_eval(row,*args,cap,strict)
                    records[key]=stats
                    samples.append(matrix)
                setting=("equal" if strict else "limit")+str(cap)
                table=summarize(samples,records,cap,len(row[0]))
                report[dataset][setting]=table
                print(dataset,setting,table["actor_mac"],table["tests"]["feedback"],flush=True)
                save(folder/"budget.json",report)


if __name__=="__main__":
    os.umask(0o077)
    main(*[Path(a).resolve() for a in sys.argv[1:4]])
