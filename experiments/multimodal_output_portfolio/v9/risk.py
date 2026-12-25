"""Change only the control objective; compare the resulting choices on common outcomes."""
import media as m
import timing
from media import np,Path,json,sys


def sweep(data,event):
    a,x,p,y,w=m.banks(data,event)
    base,_,_=m.costs(p,y,w)
    loss=np.log(base)/m.ETA
    grid=[0.,.5,1.5,3.,6.]
    choices={}
    for eta in grid:
        val=loss if eta==0 else np.exp(eta*loss)
        plans,_,test,_,_=timing.policies(a,x,p,val)
        choices[eta]=plans["late"]
    result={}
    for group,ids in zip(("reference","two_phrases"),np.split(test,[len(data[2][0])]),strict=True):
        people=np.unique(a[ids])
        blocks=[ids[a[ids]==j] for j in people]
        report={}
        for eta,plan in choices.items():
            outcomes=[loss[ix,plan[ix]] for ix in blocks]
            def score(k):
                if k==0:
                    return float(np.mean([u.mean() for u in outcomes]))
                return float(np.log(np.mean([np.exp(k*u).mean() for u in outcomes]))/k)
            report[str(eta)]={"ce":[score(k) for k in grid],
                              "changes_vs_neutral":int(np.sum(plan[ids]!=choices[0.][ids]))}
        boot=np.random.default_rng(41138).integers(len(blocks),size=(9999,len(blocks)))
        def actor_moment(eta):
            return np.array([base[rows,choices[eta][rows]].mean() for rows in blocks])
        new,old=actor_moment(m.ETA),actor_moment(0.)
        draws=np.log(new[boot].mean(1)/old[boot].mean(1))/m.ETA
        result[group]=dict(fit=report,grid=grid,delta=float(np.log(new.mean()/old.mean())/m.ETA),
                           interval=np.quantile(draws,[.025,.975]).tolist(),wins=int((new<old).sum()))
    return result


if __name__=="__main__":
    base,extra=map(Path,sys.argv[1:])
    data,_=m.load_cache(base)
    other,_=m.load_cache(base,extra)
    print(json.dumps({k:sweep(data+[other[2]],e) for k,e in (("event",True),("plain",False))},
                     allow_nan=False))
