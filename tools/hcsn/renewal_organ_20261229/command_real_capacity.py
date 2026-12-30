"""Compare greedy versus exact cardinality on the already frozen validation evidence."""
import sys,time,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import command_route as r
import command_capacity as cap
import command_leader as fast
import numpy as np
from command_route import c,check,file_sha,bank,lock_weights
def capacity(mode,ev,origin,s,q,engine):
    mapping,a,b,seen,batches=ev
    g=mapping[mode]
    records=[]
    table=[]
    keys=np.array(r.all_keys(mode),dtype='<i8')
    for key in keys:
        fixed=[(s[i],int(a[i])) for i in seen if g[i]==key]
        free=[(s[i],int(b[i])) for i in sum(batches,[]) if g[i]==key]
        base=origin[:,-1]
        greedy=c.Joint(base,engine)
        for row,j in fixed:check(greedy.add(row,j),'protected')
        greedy_score=sum(int(greedy.add(row,j)) for row,j in free)
        sol=cap.solve(base,fixed,free,node_limit=10000)
        sw=fast.sweep(base,int(key),fixed,free) if mode=='winner' else None
        rep=c.Joint(base,engine)
        for row,j in fixed+[free[i] for i in sol['accepted']]:check(rep.add(row,j),'native')
        w,rad=rep.solve()
        check(w.tolist()==list(sol['bias']) and rad==sol['radius'],'CPU verification')
        check(greedy_score<=sol['upper'] and (sw is None or sw['lower']<=sol['upper']),'feasible')
        table.append(w)
        records.append(dict(groups=1,attempted=len(free),protected=len(fixed),greedy=greedy_score,
                  sweep=0 if sw is None else sw['lower'],individual=sol['individual'],
                  lower=sol['lower'],upper=sol['upper'],nodes=sol['nodes'],gaps=int(not sol['optimal'])))
    return keys,np.stack(table),{k:sum(int(d[k]) for d in records) for k in records[0]}
def run(root,pin,library,engine,out):
    t=time.monotonic()
    out.mkdir(mode=0o700)
    lib=c.g.runtime(library)
    eng=c.native.library(engine)
    with bank.read(root,pin) as f:
        x=f['validation'];W=f['origin'];y=f['validation_truth']
        s=r.dispatch(lib,x,W)
        obs=r.evidence(s,lambda ids,p:y[ids]==p)
        tables={}
        results={}
        for mode in r.NAMES:
            keys,table,metrics=capacity(mode,obs,W,s,x,eng)
            results[mode]=metrics
            tables[mode+'_keys']=keys
            tables[mode+'_table']=table
            pred=r.predict(lib,x,W,obs[0][mode],keys,table)
            protected=obs[3]
            check(np.array_equal(pred[protected],obs[1][protected]),'first retained')
            ids=sum(obs[4],[])
            check((pred[ids]==obs[2][ids]).sum()==metrics['lower'],'native accepted')
        check(results['ordered']['lower']==results['ordered']['upper']==168,'terminal')
        tables=lock_weights(out/'tables.npz',tables)
        X=f['testing']
        routing,first,_=r.routes(r.dispatch(lib,X,W))
        pred={'origin':first}
        for key in r.NAMES:
            pred[key]=r.predict(lib,X,W,routing[key],tables[key+'_keys'],tables[key+'_table'])
        lock_weights(out/'votes.npz',pred)
        held=f['testing_truth'];ids=f['testing_who'];keep=f['keep']
        full=r.report(pred,held,ids)
        unique=r.report({k:v[keep] for k,v in pred.items()},held[keep],ids[keep])
        check(full['ordered']['correct']==2529,'terminal decision')
    return dict(validation=results,bank=pin,table=file_sha(out/'tables.npz'),votes=file_sha(out/'votes.npz'),
        full=full,unique=unique,scripts={p.name:file_sha(p) for p in map(Path,[__file__,cap.__file__,fast.__file__,r.__file__])},
        elapsed=time.monotonic()-t,passes=all(v['gaps']==0 for v in results.values()))
if __name__=='__main__':
    root,pin,library,engine,out=sys.argv[1:]
    print(json.dumps(run(Path(root),pin,Path(library),Path(engine),Path(out)),sort_keys=True,indent=1))
