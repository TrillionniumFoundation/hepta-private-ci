"""Aggregate cross-fitted first actions and within-fold collisions, never export raw rows."""
from prefix import *
from solve import run_fold,SEEDS
from collections import defaultdict
from itertools import combinations
import csv,io

ALL=np.arange(N)
def correct(p):return (p==d.y).astype(int)
def false(p):return ((p!=0)&(d.y==0)).astype(int)
def utility(p):return correct(p)-false(p)

def metrics(p,r):
    hits=correct(p)[r];errors=false(p)[r]
    return dict(n=len(r),hit=int(hits.sum()),nonempty_hit=int(hits[d.y[r]!=0].sum()),
                false_fire=int(errors.sum()),net=int(hits.sum()-errors.sum()))

def bootstrap(base,out,r):
    _,i=np.unique(d.owner[r],return_inverse=True)
    n=np.bincount(i)
    draws=np.random.default_rng(20261214).integers(len(n),size=(10000,len(n)))
    total=n[draws].sum(1)
    def interval(delta):
        mass=np.bincount(i,weights=delta[r])
        z=100*mass[draws].sum(1)/total
        return np.round(np.quantile(z,[.025,.975]),5).tolist()
    delta=correct(out)-correct(base);net=utility(out)-utility(base)
    return dict(gained=int((delta[r]>0).sum()),lost=int((delta[r]<0).sum()),
                hit_delta=int(delta[r].sum()),net_delta=int(net[r].sum()),
                hit_pp=interval(delta),net_pp=interval(net))

def collisions(scores):
    flat=defaultdict(list);folded=defaultdict(list)
    for j in ALL:
        flat[alias[j]].append(j)
        folded[SOURCE_FOLD[j],alias[j]].append(j)
    def cap(rows):return int(np.bincount(d.y[rows]).max())
    ambiguous=[r for r in folded.values()if cap(r)<len(r)]
    indices=[(i,j)for row in ambiguous for i,j in combinations(row,2)
             if d.owner[i]!=d.owner[j]and d.y[i]!=d.y[j]]
    i,j=np.array(indices).T
    assert len(i)>0 and np.array_equal(d.X[i],d.X[j])
    assert np.array_equal(SOURCE_FOLD[i],SOURCE_FOLD[j])
    out=dict(single_oracle=sum(map(cap,flat.values())),fold_oracle=sum(map(cap,folded.values())),
             fold_groups=len(folded),ambiguous_groups=len(ambiguous),
             ambiguous_n=sum(map(len,ambiguous)),ambiguous_oracle=sum(map(cap,ambiguous)),
             owner_disjoint_pairs=len(i))
    rows=np.concatenate(ambiguous)
    def within(s):
        h=correct(s.argmax(1))
        gains=np.array([int(h[r].sum())-cap(r)for r in ambiguous])
        match=(s[i,d.y[i]]-s[j,d.y[i]])+(s[j,d.y[j]]-s[i,d.y[j]])
        wins=int((match>1e-10).sum());losses=int((match< -1e-10).sum())
        return dict(ambiguous_hit=int(h[rows].sum()),groups_above=int((gains>0).sum()),
                    above_sum=int(gains[gains>0].sum()),paired_both_right=int((h[i]*h[j]).sum()),
                    wins=wins,losses=losses,ties=len(i)-wins-losses)
    out['methods']={k:within(s)for k,s in scores.items()}
    for k in ('wsp','wsp_wide','mute'):
        m=out['methods'][k]
        assert m['ties']==len(i)and not m['paired_both_right'] and not m['groups_above']
    return out

def summarize(scores):
    pred={k:s.argmax(1)for k,s in scores.items()}
    assert all(np.isfinite(s).all()for s in scores.values())
    assert np.array_equal(pred['joint'],pred['central'])
    strata={'all':ALL}
    strata.update({k:np.flatnonzero(DOMAIN==i)for i,k in enumerate(DOMAINS)})
    strata.update({k:np.flatnonzero(d.source==i)for i,k in enumerate(TEACHERS)})
    report=dict(metrics={s:{k:metrics(p,r)for k,p in pred.items()}for s,r in strata.items()},
                collisions=collisions(scores))
    report['comparisons']={}
    for a,b in (('wsp','joint'),('wsp_wide','joint'),('average','joint'),('wsp','lexical'),
                ('joint','lexical'),('language','joint'),('now','joint')):
        report['comparisons'][b+'_vs_'+a]={k:bootstrap(pred[a],pred[b],v)
                  for k,v in strata.items()if k in ('all','airline','retail')}
    return report

def encode(rows):
    buf=io.StringIO()
    out=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    out.writeheader()
    out.writerows(rows)
    return buf.getvalue().encode()

def run(tau):
    names=['design.md','prefix.py','solve.py','evaluate.py']
    pins={k:sha((HERE/k).read_bytes())for k in names}
    corpus=Corpus(tau)
    modes=('purge','reference')
    scores={k:{}for k in modes}
    tested={k:np.zeros(N,int) for k in modes}
    error={k:np.zeros(2)for k in modes}
    rows=[]
    for mode,f,tr,te in corpus.splits():
        result,delta,err=run_fold(tr,te,f,corpus)
        error[mode]=np.maximum(error[mode],[delta,err])
        for name,s in result.items():
            if name not in scores[mode]:
                scores[mode][name]=np.full((N,27),np.nan)
            scores[mode][name][te]=s
            rows.append(dict(mode=mode,fold=f,method=name,train=len(tr),
                            **metrics(scores[mode][name].argmax(1),te)))
        tested[mode][te]+=1
        print(f,mode,len(tr),'coefficient and score errors under 1e-8',flush=True)
    assert all(np.all(t==1) for t in tested.values())
    assert all(error[k].max()<1e-8 for k in modes)
    assert pins=={k:sha((HERE/k).read_bytes())for k in names}
    result=dict(sources=pins,audit=corpus.audit,central_max_errors_below=1e-8,
                seeds=list(SEEDS),reports={k:summarize(scores[k])for k in modes})
    return {'results.json':(json.dumps(result,sort_keys=True,indent=2)+'\n').encode(),
            'folds.csv':encode(rows)}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('--tau',required=True,type=Path)
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    for name,b in run(a.tau).items():
        if a.write:(HERE/name).write_bytes(b)
        assert (HERE/name).read_bytes()==b,name
        print(name,sha(b))
