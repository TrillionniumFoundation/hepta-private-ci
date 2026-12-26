"""Allocate an additive rank budget after all inputs are known."""
from itertools import product
import media as m
from media import np,json,sys,Path
from offline import observe,WIDTH

DEPTH=4
BASE=4
STATES=sorted([t for t in product(range(DEPTH+1),repeat=3) if sum(t)<=DEPTH],key=sum)
INDEX={s:i for i,s in enumerate(STATES)}
FRACTIONS=(.05,.10,.20,.40)
# 32 observed features. Open loop scores 35 states; feedback at most four 3-way regressions.
RESERVE=32*len(STATES)


def menu(width,ratio):
    limit=int(1664*width*ratio)
    fixed=4*width
    rates=width+WIDTH[1:]
    start=fixed+BASE*int(rates.sum())
    grant=(limit-start-RESERVE)//DEPTH
    if grant<0:
        raise ValueError("initial draft does not fit")
    ranks=np.minimum(BASE+(grant*np.array(STATES))//rates,
                     np.minimum(width,WIDTH[1:]))
    costs=fixed+ranks@rates
    assert np.all(costs+RESERVE<=limit)
    return ranks,costs,limit


def rank_factors(x,y,train,offset):
    z=x[train]
    center,scale=z.mean(0),np.maximum(z.std(0),.035)
    obs=(x-center)/scale
    z=obs[train]
    target=y[train]-offset[train]
    bias=target.mean(0)
    system=z.T@z
    system.flat[::len(system)+1]+=.65*len(z)
    weight=np.linalg.solve(system,z.T@(target-bias))
    fitted=z@weight
    u,d,v=np.linalg.svd(fitted,full_matrices=False)
    # Fold the right singular vectors into the linear readout once, off the inference path.
    return obs,weight@v.T,v,offset+bias


def build(data,event):
    actors,states,p,y,w=m.banks(data,event)
    x=states[-1]
    d=x.shape[1]
    ranks=[menu(d,f)[0] for f in FRACTIONS]
    all_ranks=np.vstack(ranks)
    n=len(x)
    # Full four-head prediction is a diagnostic baseline. Only the text row goes into each draft.
    full=m.costs([p[-1]]*3,y,w)[0][:,0]
    qtext=np.exp(-.5*((p[-1][0]-y[0])**2).sum(1))
    folds=[(actors<48)&(actors%4==i) for i in range(4)]+[actors>=48]
    last=x[:,4:104]
    cache={}
    for lane,offset in enumerate((np.zeros_like(y[1]),last,np.tile(last,(1,6)))):
        needed=np.unique(all_ranks[:,lane])
        for rank in needed:
            cache[lane,rank]=np.empty_like(offset)
        for hold in folds:
            obs,a,b,base=rank_factors(x,y[lane+1],(actors<48)&~hold,offset)
            now=base[hold]
            prev=0
            for rank in needed:
                # Aggregate counterfactuals are computed offline. The chosen path only adds new columns.
                upto=min(rank,b.shape[0])
                now=now+(obs[hold]@a[:,prev:upto])@b[prev:upto]
                cache[lane,rank][hold]=np.rint(255*now.clip(0,1))/255
                prev=upto
    quality={key:np.exp(-((q-y[key[0]+1])**2).mean(1)/w[key[0]+1]) for key,q in cache.items()}
    all_banks=[]
    for bank in ranks:
        moments,signals=[],[]
        for state,rr in zip(STATES,bank,strict=True):
            keys=list(enumerate(rr))
            g=np.column_stack([qtext]+[quality[k] for k in keys])
            moments.append(np.exp(m.ETA*(1-.15*g.sum(1)-.4*g.prod(1))))
            signals.append(None if sum(state)==DEPTH else
                 observe(x,[p[-1][0]]+[cache[k] for k in keys]))
        all_banks.append((np.column_stack(moments),signals))
    return actors,d,full,all_banks


def children(s):
    if sum(s)==DEPTH:
        return []
    return [INDEX[tuple(a+int(j==i) for j,a in enumerate(s))] for i in range(3)]


def schedule(actors,moments,signals,save=None):
    n=len(actors)
    fit=actors<48
    dev=np.unique(actors[(actors>=48)&(actors<64)])
    fix=np.mean([moments[actors==j].mean(0) for j in dev],0).argmin()
    folds=[(fit&(actors%4!=k),fit&(actors%4==k)) for k in range(4)]+[(fit,~fit)]
    def regress(obs,target):
        out=np.empty_like(target)
        for tr,ev in folds:
            out[ev]=m.ridge(obs,target,np.flatnonzero(tr),np.flatnonzero(ev),.12)
        return out
    # Predict improvement relative to immediate stop at the current state.
    assert signals[0].shape[1]==32
    pre=regress(signals[0],moments-moments[:,[0]]).argmin(1)
    cont=np.empty_like(moments)
    policy={}
    ii=np.arange(n)
    for i in reversed(range(len(STATES))):
        dest=children(STATES[i])
        if not dest:
            cont[:,i]=moments[:,i]
            continue
        target=cont[:,dest]-moments[:,[i]]
        if save is not None:
            save(i,signals[i][fit],target[fit])
        adv=regress(signals[i],target)
        which=np.c_[np.zeros(n),adv].argmin(1)
        cont[:,i]=np.column_stack([moments[:,i],cont[:,dest]])[ii,which]
        policy[i]=np.array([i]+dest)[which]
    final=np.zeros(n,int)
    live=np.ones(n,bool)
    for _ in range(DEPTH):
        active=final.copy()
        for pos in np.unique(active[live]):
            ids=np.flatnonzero((active==pos)&live)
            if pos not in policy:
                continue
            final[ids]=policy[pos][ids]
            live[ids]=final[ids]!=pos
    assert np.array_equal(cont[:,0],moments[ii,final])
    return dict(static=np.full(n,fix),initial=pre,feedback=final,oracle=moments.argmin(1))


def measure(actor,d,frac,idx,moments,plans,full):
    ranks,cost,limit=menu(d,frac)
    groups=[idx[actor[idx]==i] for i in np.unique(actor[idx])]
    means={name:np.array([moments[g,v[g]].mean() for g in groups]) for name,v in plans.items()}
    means["full"]=np.array([full[g].mean() for g in groups])
    ce={name:float(np.log(z.mean())/m.ETA) for name,z in means.items()}
    boot=np.random.default_rng(370992).integers(len(groups),size=(9999,len(groups)))
    checks={}
    for name in ("static","initial"):
        a,b=means["feedback"],means[name]
        ratio=np.log(a[boot].mean(1)/b[boot].mean(1))/m.ETA
        checks[name]=[float(ce["feedback"]-ce[name]),*map(float,np.quantile(ratio,[.025,.975])),int((a<b).sum())]
    acts=plans["feedback"][idx]
    reserve=dict(static=0,initial=RESERVE,feedback=4*3*32)
    work={k:float((cost[plans[k][idx]].mean()+v)/(1664*d)) for k,v in reserve.items()}
    return dict(ce=ce,feedback_minus=checks,mean_linear_share_bound=work,
                max_dynamic=int(cost[acts].max()+reserve["feedback"]),cap=limit,
                fixed_ranks=ranks[plans["static"][0]].tolist(),switches=int((plans["initial"][idx]!=acts).sum()),
                steps=np.bincount(np.array(STATES)[acts].sum(1),minlength=5).tolist())


def run(data):
    result={}
    for name,event in [("ordinary",False),("event",True)]:
        a,d,full,banks=build(data,event)
        test=np.split(np.flatnonzero(a>=64),[len(data[2][0])])
        result[name]={}
        for f,(t,z) in zip(FRACTIONS,banks,strict=True):
            plans=schedule(a,t,z)
            result[name][str(f)]=[measure(a,d,f,g,t,plans,full) for g in test]
    return result


if __name__=="__main__":
    base,extra=map(Path,sys.argv[1:])
    data,_=m.load_cache(base)
    other,_=m.load_cache(base,extra)
    print(json.dumps(run(data+[other[2]]),allow_nan=False))
