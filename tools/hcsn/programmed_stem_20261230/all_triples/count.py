"""Finite Cartesian products of observed inputs, not new independent data."""
from collections import Counter,defaultdict
import json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from orbit_field import verify as V, select_child as S
from digit_pipeline.pipeline import tag,encode,unique,check

LOCK=json.loads((HERE.parent/'orbit_field/LOCK.json').read_text())


def partition(old,new,voices,truth,k):
    bins=defaultdict(list)
    for i,row in enumerate(voices):
        d=unique(row)
        if d is None:
            continue
        key=(d,tuple(sorted(range(10),key=lambda j:(-row[j],j))[:k]))
        bins[key].append(i)
    useful=tainted=clean=single=0
    for (d,_),indices in bins.items():
        yes=sum(int(truth[i]==d) for i in indices)
        if not yes:
            continue
        useful+=1
        if len(indices)>yes:
            tainted+=1
            continue
        single+=int(len(indices)==1)
        # All new correct triggers over these bins would avoid a wrong voice,
        # even under exhaustive re-pairing, but other modalities may be wrong.
        same=(truth==d)
        x=(new[0]==d)&same
        y=(new[1]==d)&same
        gain=int(x.sum()*y.sum()-(x&(old[0]==d)).sum()*(y&(old[1]==d)).sum())
        clean+=yes*gain
    return dict(k=k,useful=useful,impure=tainted,pure=useful-tainted,
                pure_singletons=single,eligible_added_correct=clean)


def aggregate(old,new,truth):
    p0,i0,v0=old
    p1,i1,v1=new
    check(np.array_equal(v0,v1))
    selected={}
    result=Counter()
    for d in range(10):
        yes=truth==d
        vp=int(np.count_nonzero((v0==d)&yes))
        vn=int(np.count_nonzero((v0==d)&~yes))
        def product(p,i):
            return (int(np.count_nonzero(p)*np.count_nonzero(i)),
                    int(np.count_nonzero(p&yes)*np.count_nonzero(i&yes)))
        a,b=product(p0==d,i0==d)
        c,e=product(p1==d,i1==d)
        f,g=product((p0==d)&(p1==d),(i0==d)&(i1==d))
        stats=dict(tp_voice=vp,fp_voice=vn,add_pairs=c-f,drop_pairs=a-f,
                   add_correct=(e-g)*vp,add_voice_conflict=(e-g)*vn,
                   add_harm=(c-f)*(vp+vn)-(e-g)*vp,
                   drop_correct=(b-g)*vp,drop_harm=(a-f)*(vp+vn)-(b-g)*vp,
                   keep_correct=g*vp,keep_harm=f*(vp+vn)-g*vp)
        check(stats['add_voice_conflict']<=stats['add_harm'])
        selected[str(d)]=stats
        result.update(stats)
    return selected,dict(result)


def brute(old,new,truth):
    # Different calculation: explicit n*n*n boolean comparisons, one plane per pen.
    hist=np.zeros(7,np.int64)
    i0,v=old[1][:,None],old[2][None,:]
    i1=new[1][:,None]
    a=(i0==v)&(v>=0)
    b=(i1==v)&(v>=0)
    for j,d in enumerate(truth):
        was=a&(old[0][j]==v)
        now=b&(new[0][j]==v)
        correct=(v==d)&(truth[:,None]==d)&(truth[None,:]==d)
        extra=now&~was
        hist+=np.array([np.count_nonzero(extra&correct),np.count_nonzero(extra&~correct),
                        np.count_nonzero(was&~now&correct),np.count_nonzero(was&~now&~correct),
                        np.count_nonzero(was&now&correct),np.count_nonzero(was&now&~correct),
                        np.count_nonzero(extra&(v==d)&(truth[:,None]==d)&(truth[None,:]!=d))])
    return dict(zip(('add_correct','add_harm','drop_correct','drop_harm','keep_correct',
                     'keep_harm','add_voice_conflict'),map(int,hist),strict=True))


def process(weights,rows,meta,key):
    names=LOCK['parent'],LOCK['chosen']
    ranks=S.observe(weights,rows,names)
    if key=='third':
        data=json.loads((HERE.parent/'orbit_field/THIRD.json').read_text())
        wanted=[data['parent'],data['candidate']]
    else:
        data=json.loads((HERE.parent/'orbit_field/DEVELOPMENT.json').read_text())['measured'][key]
        wanted=[data[n] for n in names]
    def heads(name,ref):
        r=dict(zip(S.MODES,[ranks[k] for k in name.split('+')],strict=True))
        check(tag(encode(r))==ref['rank_digest'])
        return np.array([[unique(t) if unique(t) is not None else -1 for t in v] for v in r.values()])
    old,new=[heads(n,s) for n,s in zip(names,wanted,strict=True)]
    truth=np.array([x[0] for x in meta])
    digits,totals=aggregate(old,new,truth)
    explicit=brute(old,new,truth)
    check(all(totals[k]==v for k,v in explicit.items()))
    parts=[partition(old,new,ranks['voice_base'],truth,k) for k in (1,2,3,4,10)]
    return dict(n=len(rows),triples=len(rows)**3,by_digit=digits,full=totals,brute=explicit,partitions=parts)


def run(data,weights):
    a,m=V.panel(data)
    b,n,_=V.second(data,m)
    c,p,_=V.reserve(data,m+n)
    result={key:process(weights,x,y,key) for key,x,y in (
        ('prior',a,m),('reserve',b,n),('third',c,p))}
    return dict(panels=result,triples=sum(t['triples'] for t in result.values()),
                authority='DENY_ALL',executed=False,external_actions=0)


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
