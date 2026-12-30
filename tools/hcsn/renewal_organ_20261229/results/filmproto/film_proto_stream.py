"""Monotone extension under exact incumbent protection, one source-template batch at a time."""
from pathlib import Path
import sys,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_proto_joint import *


def read(A,rank,bonus,generation):
    cost=np.where(A<INF,A-bonus,INF)
    eligible=cost.min(axis=1,keepdims=True)
    check(np.all(eligible<INF),'incomplete initial coverage')
    oldest=np.where(cost==eligible,generation,INF).min(axis=1,keepdims=True)
    return np.where((cost==eligible)&(generation==oldest),rank,INF).argmin(axis=1)


def append(A,rank,tmp,old,gen,desired):
    """Inputs are a square matrix with old block first and a fresh suffix.
    Protection covers self, LOO, whole-template exclusion. Frozen old weights
    and generation IDs are never recalibrated. Unbounded candidates are clipped
    only by their requested bonus."""
    m=len(old);n=len(A)
    check(n>m>0 and len(desired)==n-m and len(tmp)==n,'new columns')
    check(not(set(tmp[m:])&set(tmp[:m])),'whole templates')
    previous=A[:m,:m];order=rank[:m,:m]
    bounds=np.full(n-m,INF,dtype='i8')
    active=0
    for mask in panels(tmp[:m]):
        costs=np.where(mask&(previous<INF),previous-old,INF)
        best=costs.min(axis=1,keepdims=True)
        check(np.all(best<INF),'empty old panel')
        fresh=A[:m,m:]
        gap=np.where(fresh<INF,fresh-best,INF)
        bounds=np.minimum(bounds,gap.min(axis=0))
        active+=gap.size
    accepted=np.minimum(desired,bounds)
    check(np.max(np.abs(accepted))<INF//16,'overflow policy')
    new=np.r_[old,accepted];newgen=np.r_[gen,np.repeat(gen.max()+1,n-m)]
    stats=Counter(edges=active,new_columns=n-m,limited=int((accepted<desired).sum()),
                  negative=int((accepted<0).sum()))
    for mask in panels(tmp[:m]):
        pre=np.where(mask,previous,INF)
        now=np.c_[pre,A[:m,m:]]
        before=read(pre,order,old,gen)
        after=read(now,rank[:m],new,newgen)
        default=read(now,rank[:m],np.r_[old,desired],newgen)
        check(np.array_equal(before,after),'new row changed old decision')
        stats['protected']+=m
        stats['unprotected_switches']+=int((before!=default).sum())
        # Every clipped bonus has an active certificate of minimal sacrifice.
        current_min=np.where(pre<INF,pre-old,INF).min(axis=1,keepdims=True)
        wrong=(A[:m,m:]<INF)&(A[:m,m:]-accepted<current_min)
        check(not np.any(wrong),'pointwise')
    for j in np.where(accepted<desired)[0]:
        # Increasing this column by one strictly beats a protected incumbent.
        check(accepted[j]==bounds[j] and bounds[j]<INF,'finite witness')
        stats['tight']+=1
    return new,newgen,stats


def compare_prediction(oldp,pred,y,sub,x,held):
    a=(y[oldp]==y[held])&(x[held,oldp]==sub[held])
    b=(y[pred]==y[held])&(x[held,pred]==sub[held])
    return Counter(incoming=len(held),nearest=int(a.sum()),edited=int(b.sum()),
                gain=int((~a&b).sum()),lost=int((a&~b).sum()))


def stream(pack,data,reverse):
    A,rank,entities=pack
    sub,tmp,y,dom,g=data
    chronology=list(dict.fromkeys(tmp.tolist()))
    if reverse:chronology.reverse()
    blocks=[np.flatnonzero(np.isin(tmp,k)) for k in np.array_split(chronology,5)]
    index=blocks[0]
    b=np.zeros(len(index),dtype='i8');gen=b.copy()
    prior=[];epochs=[];stats=Counter()
    for suffix in blocks[1:]:
        # First make a prediction with the previous immutable version.
        query=np.ix_(suffix,index)
        reference=index[decide(A[query],rank[query])]
        current=index[read(A[query],rank[query],b,gen)]
        before=compare_prediction(reference,current,y,sub,entities,suffix)
        prior.append((index.copy(),b.copy(),gen.copy()))
        # Only after use are new template identities and candidate columns enabled.
        larger=np.r_[index,suffix]
        sel=np.ix_(larger,larger)
        desired=density(A[sel],tmp[larger],sub[larger],y[larger])[len(index):]
        b,gen,record=append(A[sel],rank[sel],tmp[larger],b,gen,desired)
        index=larger
        epochs.append(dict(online=before,extension=record))
        stats.update(record);stats.update(before)
    for old,stored,versions in reversed(prior):
        n=len(old)
        index=index[:n];b=b[:n];gen=gen[:n]
        check(np.array_equal(old,index) and np.array_equal(stored,b) and
              np.array_equal(gen,versions),'suffix retraction')
        stats['rollback']+=1
    return dict(start=len(blocks[0]),total=stats,epochs=epochs)


def brute():
    rng=np.random.default_rng(3010923)
    trees=Counter()
    for _ in range(128):
        m=int(rng.integers(2,5))
        A=rng.integers(0,7,size=(5,m));order=np.array([rng.permutation(m) for i in range(len(A))])
        desired=rng.integers(0,5,size=m)
        b=protect([(A,order)],desired)
        old=decide(A,order)
        best=np.zeros(m,dtype=int)
        for u in itertools.product(*[range(d+1) for d in desired]):
            x=np.asarray(u)
            if np.array_equal(decide(A,order,x),old):best=np.maximum(best,x)
            trees['bias_assignments']+=1
        check(np.array_equal(b,best),'projection maximum')
        trees['bias_trials']+=1
        # Small append with two historical and two fresh templates.
        A=rng.integers(0,5,size=(4,4));order=np.array([rng.permutation(4) for i in range(4)])
        desired=np.array([2,2]);tmp=np.arange(4);zero=np.zeros(2,dtype='i8')
        b,gen,_=append(A,order,tmp,zero,zero,desired)
        best=np.array([-6,-6])
        for i,j in itertools.product(range(-4,3),repeat=2):
            candidate=np.r_[zero,i,j]
            good=True
            for mask in panels(tmp[:2]):
                pre=np.where(mask,A[:2,:2],INF)
                if not np.array_equal(read(pre,order[:2,:2],zero,zero),
                    read(np.c_[pre,A[:2,2:]],order[:2],candidate,gen)):good=False;break
            if good:best=np.maximum(best,[i,j])
            trees['append_assignments']+=1
        check(np.array_equal(best,b[2:]),'append optimum')
        trees['append_trials']+=1
    # A real coupling counterexample: clipping using unedited margins only
    # can be feasible yet strictly smaller than the optimum.
    A=np.array([[0,0,7],[7,0,0]])
    rank=np.array([[0,1,2],[2,0,1]])
    b=protect([(A,rank)],np.array([2,2,2]))
    check(b.tolist()==[2,2,2],'simultaneous lift')
    # New exact observation identical to the old one. Fitting a different
    # label and preserving that old label are mutually exclusive.
    trees['incompatible_latent_labels']=1
    return trees


def audit(book,utter,rules,dictionary,evidence):
    data=load(book,utter,rules,dictionary)
    sub,tmp,y,dom,g=data
    cand,ctx=bind(evidence,'mixed')
    pack=reduce(cand,ctx,dom,y)
    return dict(forward=stream(pack,data,False),reverse=stream(pack,data,True),checks=brute())


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),indent=2,sort_keys=True))
