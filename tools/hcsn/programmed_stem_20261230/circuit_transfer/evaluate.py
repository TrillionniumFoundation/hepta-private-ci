"""After decisions and random draw, score exact locations and audit remaining items."""
from math import comb
from freeze import *

def gold(y):
    out=set()
    bio_errors=0
    all_types=Counter()
    for n,row in enumerate(y):
        i=0
        while i<len(row):
            tag=row[i]
            if tag=='O':
                i+=1
                continue
            prefix,kind=tag.split('-')
            assert prefix in ('I','B')
            bio_errors+=int(prefix!='B')
            j=i+1
            while j<len(row) and row[j]=='I-'+kind:j+=1
            if kind=='LOC':out.add((n,i,j))
            all_types[kind]+=1
            i=j
    return out,bio_errors,dict(all_types)

def upper(N,m,k,alpha_denom=40):
    # Worst retained error count compatible with P_F[X<=k] > alpha.
    assert 0<=k<=m<=N
    d=comb(N,m)
    def plausible(f):
        return alpha_denom*sum(comb(f,x)*comb(N-f,m-x) for x in range(k+1))>d
    lo=k
    hi=N-m+k+1
    assert plausible(lo)
    while hi-lo>1:
        mid=(lo+hi)//2
        if plausible(mid):lo=mid
        else:hi=mid
    return lo-k
def check_draw(added,idx,truth):
    n=len(added)
    assert idx==sorted(set(idx)) and len(idx)==n//2 and all(0<=i<n for i in idx)
    gold={a[:3] for a in added if a[:3] in truth}
    draws=[a for i,a in enumerate(added) if i in set(idx)]
    k=sum(a[:3] not in truth for a in draws)
    left=n-len(idx)
    bound=upper(n,len(idx),k)
    lo=left-bound
    safety=lo>=5 and 6*bound<=left and lo-5*bound>0
    actual=n-len(gold)-k
    return dict(original=n,audited=len(idx),errors_seen=k,held=left,
        max_errors=bound,min_correct=lo,min_utility=lo-5*bound,pass_gate=safety,
        actual_errors=actual,actual_correct=left-actual,
        actual_utility=left-6*actual,bound_holds=actual<=bound,
        approved_correct=(left-actual) if safety else 0,approved_errors=actual if safety else 0)
def metrics(pred,base,truth,rows):
    pred={(n,i,j) for n,i,j,r in pred if n in rows}
    t={v for v in truth if v[0] in rows}
    old={(n,i,j) for n,i,j,r in base if n in rows}
    assert old<=pred
    n=len(pred)
    tp=len(pred&t)
    k=len(pred-old)
    u=len((pred-old)&t)
    b=k-u
    impacted={v[0] for v in pred^t}
    old_bad={v[0] for v in old^t}
    return dict(n_sent=len(rows),exact_sent=len(rows)-len(impacted),gold=len(t),answered=n,
           tp=tp,fp=n-tp,fn=len(t)-tp,f1=2*tp/max(1,n+len(t)),old_lost=len(old-pred),
           new_tp=u,new_fp=b,utility=u-5*b,precision_new=(u/k if k else None),
           sentences_fixed=len(old_bad-impacted),sentences_lost=len(impacted-old_bad))
def run(path):
    locked()
    bank=json.loads((HERE/'WEIGHTS.json').read_bytes())
    facts=json.loads((HERE/'DECISIONS.json').read_bytes())
    samples=json.loads((HERE/'SAMPLES.json').read_bytes())
    assert prepare(path,bank)==facts
    reports={}
    for lang in PINS:
        train_ids={tuple(s.casefold() for s in row) for row in words(path,lang,'train')}
        prior=train_ids.copy()
        for split in ('dev','test'):
            label=lang+'-'+split
            x=words(path,lang,split)
            pred=predictions(lang,x,bank[lang]['weights'])
            tags=json.loads((path/(label+'-tags.json')).read_bytes())
            assert len(x)==len(tags) and all(len(z)==len(w) for z,w in zip(tags,x))
            t,ill,counts=gold(tags)
            fresh=set()
            for i,row in enumerate(x):
                q=tuple(s.casefold() for s in row)
                if q not in prior:fresh.add(i)
                prior.add(q)
            base=pred['frozen']
            allrows=set(range(len(x)))
            z=dict(tags=sha(pack(tags)),broken_iob=ill,type_counts=counts,
                   all={k:metrics(v,base,t,allrows) for k,v in pred.items()},
                   unique={k:metrics(v,base,t,fresh) for k,v in pred.items()})
            added=sorted(set(pred['guard'])-set(base))
            assert sha(pack(added))==facts[label]['added']
            byrole={}
            for r in ROLES:
                new=[a for a in added if a[-1]==r]
                truth={v for v in t if context(lang,x[v[0]],v[1])==r}
                byrole[r]=dict(gold=len(truth),
                       new_true=sum(a[:3] in t for a in new),new_false=sum(a[:3] not in t for a in new))
            z['roles']=byrole
            if split=='test':z['audit']=check_draw(added,samples[lang],t)
            reports[label]=z
    return reports
if __name__=='__main__':
    dump(HERE/'RESULTS.json',run(Path(sys.argv[1])))
