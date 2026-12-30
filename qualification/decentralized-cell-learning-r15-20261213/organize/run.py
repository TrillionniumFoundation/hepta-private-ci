"""Delayed per-account Hedge on strictly held sources and accounts."""
from collections import defaultdict
from pathlib import Path
import hashlib,sys,json,math
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'graph'))
from confidence import np,d,X,y,encode,decode

def streams():
    alias=np.unique(X,axis=0,return_inverse=True)[1]
    for f,blocks,te in d.splits(True):
        outer=np.concatenate(blocks)
        split=(f%5+1)%5
        link=outer[d.fold[outer]==split]
        fit=outer[(d.fold[outer]!=split)&~np.isin(d.prefix[outer],d.prefix[link])&~np.isin(alias[outer],alias[link])]
        sources=sorted(set(d.source[fit]))
        heads=np.stack([d.scores(d.rebuild(fit[d.source[fit]==s]),te) for s in sources],axis=1)
        msg=encode(heads,False)
        a,m,_=decode(msg,False)
        one=np.eye(27)[a]
        plain=one.sum(1).argmax(1)
        fine=(one*m[:,:,None]).sum(1).argmax(1)
        acts=np.column_stack((np.zeros(len(te),int),a,plain,fine))
        agreements=np.sum(np.diff(np.sort(a,axis=1),axis=1)!=0,axis=1)
        topic=4*agreements+2*(a==0).any(1)+(m.max(1)>.5)
        buckets=dict(global_link=np.zeros_like(plain),agree=agreements,split=topic,
            random=np.random.default_rng(744+f).integers(12,size=len(te)))
        yield f,te,acts,buckets,msg

def season(te,actions,bucket,c):
    n,k=actions.shape
    owners=np.unique(d.owner[te])
    eta=math.sqrt(8*math.log(k)/len(owners))
    # Only the scorer reads labels. Each tuple below is disclosed as a unit.
    groups=[]
    correct=actions==y[te,None]
    false=(actions!=0)&(y[te,None]==0)
    gain=correct.astype(float)-c*false
    for u in owners:
        rows=np.flatnonzero(d.owner[te]==u)
        part=[]
        for t in np.unique(bucket[rows]):
            r=rows[bucket[rows]==t]
            feedback=gain[r].sum(0)/len(rows)
            ev=np.stack((feedback,gain[r].sum(0),correct[r].sum(0),false[r].sum(0)))
            part.append((t,len(r)/len(rows),ev))
        groups.append(part)
    count=1+int(bucket.max())
    fixed=np.zeros((count,k))
    square=np.zeros(count)
    for group in groups:
        for t,m,ev in group:
            fixed[t]+=ev[0]
            square[t]+=m*m
    bound=(c+1)*np.sum((square>0)*math.log(k)/eta+eta*square/8)
    archive=[]
    for seed in range(8):
        order=np.random.default_rng(8335+seed).permutation(len(groups))
        scores=np.zeros_like(fixed)
        total=np.zeros((4,k+2))
        for index in order:
            latest=[]
            for t,m,ev in groups[index]:
                values=scores[t]*eta/(c+1)
                q=np.exp(values-values.max())
                p=q/q.sum()
                best=int(np.argmax(p))
                # A single owner never contributes twice to the same update.
                latest.append((t,ev,p,best))
            for t,ev,p,best in latest:
                total[:,:k]+=ev
                total[:,k]+=ev@p
                total[:,k+1]+=ev[:,best]
                scores[t]+=ev[0]
        np.testing.assert_allclose(scores,fixed,atol=1e-11)
        opt=fixed.max(1).sum()
        assert opt-total[0,k] <= bound+1e-9
        archive.append((total,opt,bound))
    return np.stack([x[0] for x in archive]),opt,bound,len(groups),int(sum(square>0))

def main():
    sinks=defaultdict(list)
    digest=hashlib.sha256()
    for f,te,actions,buckets,msg in streams():
        digest.update(msg)
        for c in [0,1,2]:
            for name,bucket in buckets.items():
                sinks[c,name].append(season(te,actions,bucket,c))
    out={}
    for (c,name),records in sinks.items():
        assert len(records)==20
        x=sum(t[0] for t in records)
        n=sum(t[3] for t in records)
        opt,bnd=[sum(t[i] for t in records)/n for i in (1,2)]
        assert int(x[0,2,5])==10459 and int(x[0,3,5])==1043
        data={}
        for i,label in enumerate(['wait','a','b','c','plain','gap','mixture','deterministic']):
            value=x[:,0,i]/n
            data[label]=[round(float(z),7) for z in [value.mean(),value.min(),value.max(),*x[:,1:,i].mean(0)]]
        out[str(c)+'_'+name]=dict(groups=n,used=sum(t[4] for t in records),value=data,
            oracle=round(opt,7),regret_bound=round(bnd,7))
    return dict(msg=digest.hexdigest(),rows=len(y),results=out)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(main(),indent=2,sort_keys=True))
