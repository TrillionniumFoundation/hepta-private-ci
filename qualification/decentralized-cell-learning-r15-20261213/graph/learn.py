"""Learn cross-source AND edges from one byte per local head. No test labels in structure."""
import sys,hashlib,json,random
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'refit'))
from compare_heads import d,np,X,Y,y,solve

def design(votes):
    assert votes.shape[1]==3 and votes.max()<27
    return np.column_stack([np.ones(len(votes)),np.eye(27)[votes].reshape(len(votes),81)])

def expand(z,pairs):
    i,j=np.asarray(pairs).T
    return np.column_stack([z,z[:,i]*z[:,j]])

def ridge(x,target):
    return solve(x.T@x+4*np.eye(x.shape[1]),x.T@target)

def loss(x,b,target):
    return float(((x@b-target)**2).sum()+4*(b**2).sum())

def select(x,v,y):
    candidates=sorted({(1+27*i+int(a[i]),1+27*j+int(a[j])) for a in v for i in range(3) for j in range(i+1,3)})
    h=expand(x,candidates)[:,x.shape[1]:]
    g=x.T@x+4*np.eye(x.shape[1])
    t=x.T@h
    b=solve(g,x.T@y)
    r=h.T@y-t.T@b
    s=h.T@h-t.T@solve(g,t)+4*np.eye(len(candidates))
    before=loss(x,b,y)
    used=[]
    edges=[]
    drop=0.
    for _ in range(24):
        gain=(r**2).sum(1)/np.diag(s)
        gain[used]=-1
        k=int(gain.argmax())
        assert gain[k]>=0 and s[k,k]>=4-1e-8
        used.append(k)
        drop+=gain[k]
        edges.append((*candidates[k],int(h[:,k].sum()),float(gain[k])))
        q=s[:,k]/s[k,k]
        r-=np.outer(q,r[k])
        s-=np.outer(q,s[k])
        s[k,k]=4.
    pairs=[e[:2] for e in edges]
    z=expand(x,pairs)
    after=loss(z,ridge(z,y),y)
    assert abs(after-before+drop)<1e-6
    return pairs,edges

def rewire(pairs,rng):
    prior=Counter(k for e in pairs for k in e)
    result=list(pairs)
    def colors(e):
        return tuple((k-1)//27 for k in e)
    for _ in range(512):
        i,j=rng.sample(range(len(result)),2)
        if colors(result[i])!=colors(result[j]):continue
        (a,b),(c,d)=result[i],result[j]
        if (a,d) not in result and (c,b) not in result:
            result[i],result[j]=(a,d),(c,b)
    assert Counter(k for e in result for k in e)==prior and len(set(result))==24
    assert Counter(map(colors,result))==Counter(map(colors,pairs))
    return result

def run():
    folds=[]
    all_pred={}
    assigned=np.zeros(len(y),'i4')
    alias=np.unique(X,axis=0,return_inverse=True)[1]
    for f,blocks,te in d.splits(True):
        outer=np.concatenate(blocks)
        split=(f%5+1)%5
        link=outer[d.fold[outer]==split]
        fit=outer[(d.fold[outer]!=split)&~np.isin(d.prefix[outer],d.prefix[link])&~np.isin(alias[outer],alias[link])]
        for var in [d.owner,d.prefix,alias]:
            assert not np.intersect1d(var[link],var[fit]).size
        tr_eval=np.r_[link,te]
        k=len(link)
        sources=sorted(set(map(int,d.source[fit])))
        assert len(sources)==3
        heads=np.stack([d.scores(d.rebuild(fit[d.source[fit]==s]),tr_eval) for s in sources],axis=1)
        votes=heads.argmax(2).astype('u1')
        Z=design(votes)
        assert np.all(Z[:,1:].reshape(len(Z),3,27).argmax(2)==votes)
        pred={'slot'+str(i):votes[k:,i] for i in range(3)}
        best=int((votes[:k]==y[link,None]).sum(0).argmax())
        pred['chosen']=votes[k:,best]
        pred['scores']=heads[k:].mean(axis=1).argmax(1)
        pred['vote']=np.eye(27)[votes[k:]].sum(1).argmax(1)
        pred['pooled_fit']=d.scores(d.rebuild(fit),te).argmax(1)
        pred['pooled_all']=d.scores(d.rebuild(outer),te).argmax(1)
        pred['flat']=(Z[k:]@ridge(Z[:k],Y[link])).argmax(1)
        pairs,edges=select(Z[:k],votes[:k],Y[link])
        links=[]
        for i in range(9):
            p=pairs if i==0 else rewire(pairs,random.Random(20261213+37*f+i))
            z=expand(Z,p)
            label='graph' if i==0 else 'swap'+str(i)
            pred[label]=(z[k:]@ridge(z[:k],Y[link])).argmax(1)
            links.append([len(set(pairs)-set(p)),int((z[:k,-24:].sum(0)==0).sum()),int(z[k:,-24:].sum())])
        for name,a in pred.items():
            all_pred.setdefault(name,np.zeros(len(y),'u1'))[te]=a
        assigned[te]+=1
        folds.append(dict(fold=int(f),training=len(fit),calibration=k,test=len(te),sources=sources,
                          edges=edges,counts=links,chosen=best))
    assert (assigned==1).all()
    _,idx=np.unique(d.owner,return_inverse=True)
    n=idx.max()+1
    boot=np.random.default_rng(12984).integers(0,n,size=(10000,n))
    den=np.bincount(idx)[boot].sum(1)
    A=all_pred['graph']==y
    def measure(a):
        v=(a==y)
        diff=A.astype(float)-v.astype(float)
        delta=np.bincount(idx,weights=diff)[boot].sum(1)/den
        return dict(total=int(v.sum()),active=int((v&(y!=0)).sum()),extra=int(((a!=0)&(y==0)).sum()),
            paired=[float(diff.mean()),*np.quantile(delta,[.025,.975]).tolist()],
            digest=hashlib.sha256(a.tobytes()).hexdigest())
    return dict(folds=folds,summary={k:measure(v) for k,v in sorted(all_pred.items())})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(run(),sort_keys=True,indent=2))
