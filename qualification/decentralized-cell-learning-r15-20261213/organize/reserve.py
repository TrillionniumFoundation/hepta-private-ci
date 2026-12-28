"""Whole-account online rerouting under a pathwise budget relative to the HIA vote."""
from run import *
from fractions import Fraction as F

def calibrate(f):
    _,blocks,_=list(d.splits(True))[f]
    outer=np.concatenate(blocks)
    link=outer[d.fold[outer]==(f%5+1)%5]
    alias=np.unique(X,axis=0,return_inverse=True)[1]
    fit=outer[(d.fold[outer]!=(f%5+1)%5)&~np.isin(d.prefix[outer],d.prefix[link])&~np.isin(alias[outer],alias[link])]
    heads=np.stack([d.scores(d.rebuild(fit[d.source[fit]==s]),link) for s in sorted(set(d.source[fit]))],axis=1)
    a,m,_=decode(encode(heads,False),False)
    one=np.eye(27)[a]
    aa=np.column_stack((np.zeros(len(a),int),a,one.sum(1).argmax(1),(one*m[:,:,None]).sum(1).argmax(1)))
    tag=4*np.sum(np.diff(np.sort(a,axis=1),axis=1)!=0,axis=1)+2*(a==0).any(1)+(m.max(1)>.5)
    return link,aa,tag

def update(v,t,points):
    np.add.at(v,t,points/len(points))

def profit(answers,truth,c):
    return (answers==truth).astype(int)-c*((answers!=0)&(truth==0))

def fit(link,acts,tags,c):
    v=np.zeros((12,6))
    for u in sorted(set(d.owner[link])):
        rows=d.owner[link]==u
        update(v,tags[rows],profit(acts[rows],y[link[rows],None],c))
    return v

def route(prior,te,acts,tags,c,name,order):
    funds={'half':F(1,2),'two':F(2)}.get(name)
    change=F(0)
    low=F(0)
    values=prior.copy()
    hits=false=diff=0
    for u in order:
        idx=np.flatnonzero(d.owner[te]==u)
        a,t=acts[idx],tags[idx]
        n=len(a)
        baseline=a[:,5]
        table=values[t]
        k=table.argmax(1)
        advantage=table.max(1)-table[:,5]
        k[advantage<1e-10]=5
        if name=='base':k[:]=5
        proposed=a[np.arange(n),k]
        if funds is not None:
            count=int((funds+change)*n)
            for i in np.argsort(-advantage,kind='stable'):
                if proposed[i]==baseline[i]:continue
                risk=1+c*int(baseline[i]==0)
                if risk<=count:count-=risk
                else:proposed[i]=baseline[i]
        # Evaluation labels are accessed only after selecting the entire batch.
        target=y[te[idx]]
        reward=profit(proposed,target,c)
        diff+=int(sum(proposed!=baseline))
        change+=F(int(reward.sum()-profit(baseline,target,c).sum()),n)
        low=min(low,change)
        if funds is not None:assert funds+change>=0
        hits+=int(sum(proposed==target))
        false+=int(sum((proposed!=0)&(target==0)))
        if name not in ('base','frozen'):update(values,t,profit(a,target[:,None],c))
    return float(change),hits,false,diff,float(low)

def trial():
    out=defaultdict(list)
    for f,te,actions,buckets,_ in streams():
        link,calib,tags=calibrate(f)
        assert not set(d.owner[link])&set(d.owner[te])
        users=np.unique(d.owner[te])
        for c in [0,1,2]:
            prior=fit(link,calib,tags,c)
            for name in ['base','frozen','update','half','two']:
                out[str(c)+'_'+name].append([route(prior,te,actions,buckets['split'],c,name,
                    users[np.random.default_rng(8335+s).permutation(len(users))]) for s in range(8)])
    ans={}
    for label,m in out.items():
        v=np.array(m)
        sums=v.sum(0)
        gains=sums[:,0]/348
        ans[label]=dict(delta=round(gains.mean(),8),worst_order=round(gains.min(),8),best_order=round(gains.max(),8),
               minimum_fold_prefix=round(float(v[:,:,4].min()),8),hits=sums[:,1].mean(),
               false=sums[:,2].mean(),changed=sums[:,3].mean())
    assert ans['1_base']['hits']==10459 and ans['1_base']['false']==1043
    return ans
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(trial(),indent=2,sort_keys=True))
