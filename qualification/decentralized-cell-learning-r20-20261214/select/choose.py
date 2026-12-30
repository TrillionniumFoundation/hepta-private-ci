"""Train source-local proxies, then buy a global gate search only when the votes favor it."""
from pathlib import Path
import sys,struct
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'drift').exists() else D.parent/'r20'
sys.path.insert(0,str(R/'drift'))
from drift import (d,np,json,ORDER,FOLDS,partition,csr_matrix,stats,feasible,plus,factor,apply,score,
                   solve_gate,service,profile,local,bounded,intervals,word_keys,endpoints,Corpus,sha,metrics,N)
METHODS=('shared','locked','confirm','adaptive')

def unpack(buf):
    return np.array(struct.unpack('>8I',buf),dtype=np.int64).reshape(4,2)

def choose(records):
    if not records:return ['locked','locked']
    data=sum(unpack(v)for v in records)
    net=data[:,0]-data[:,1]
    return [METHODS[int(net[:k].argmax())]for k in (4,3)]

def voter(x,ids,cal,locked):
    rows=ids[~np.isin(d.owner[ids],cal)]
    hold=ids[np.isin(d.owner[ids],cal)]
    assert len(hold) and not np.intersect1d(d.owner[rows],cal).size
    a=x[rows];y=d.Y[rows]
    g,c=stats(a,y)
    h=factor(plus(g,2));w=apply(h,c)
    bits,ok,n=feasible(a,d.owner[rows])
    k=int(ok[score(a,y-a@w,bits,g).argmax()])
    pred,_,_,_,_=profile((a,y,g,c,h,w),(bits,ok),x[hold],locked,k)
    votes=[]
    for m in METHODS:
        z=pred[m]
        votes.extend((int(sum(z==d.y[hold])),int(sum((z!=0)&(d.y[hold]==0)))))
    return dict(valid_rows=len(hold),fit_rows=len(rows),candidates=len(ok),
                fits=1+len({locked,47,k}),votes=votes)

def fit(x,tr,te,gate,mode):
    rows=x[tr];y=d.Y[tr]
    parties=[d.source[tr]==j for j in sorted(set(d.source[tr]))]
    grams=[stats(rows[b],y[b]) for b in parties]
    g=sum(s[0]for s in grams)
    c=sum(s[1]for s in grams)
    a=factor(plus(g,2));w=apply(a,c)
    packet={}
    if mode=='shared':return (x[te]@w).argmax(1),None,packet
    if mode=='adaptive':
        bits,ok,_=feasible(rows,d.owner[tr])
        err=y-rows@w
        j,packet=bounded([local(rows[b],err[b],bits[b])for b in parties],g)
        gate=int(ok[j])
    if mode=='confirm':gate=47
    col=gate+int(gate>=61)
    mask=rows[:,col].toarray().ravel()>0
    assert mask.sum()>=128 and (~mask).sum()>=128
    high=[stats(rows[u&mask],y[u&mask])for u in parties]
    shared,diff,_,_,_,h1,c1=solve_gate(rows,y,mask,g,c,a,w)
    assert np.max(abs(sum(v[0]for v in high)-h1))<1e-7
    assert np.max(abs(sum(v[1]for v in high)-c1))<1e-7
    test=x[te]
    z=test[:,col].toarray().ravel()>0
    return service(test,z,shared,diff).argmax(1),gate,packet

def run_one(corpus,starts,f):
    tr,te,data=partition(f)
    pilot=data['A']
    lang=corpus.lexical(pilot)
    x=csr_matrix(np.column_stack((d.X,np.ones(N),lang[:,:512])))
    supplement=np.unique(d.owner[data['a']])
    cal=np.random.default_rng((20261215,f)).permutation(supplement)[:len(supplement)//2]
    assert not np.intersect1d(d.owner[pilot],cal).size
    for key in 'abc':
        assert np.array_equal(supplement,np.unique(d.owner[data[key]]))
    episodes=[];out=[];locked=None
    for t,active in enumerate(ORDER):
        records=[]
        if active!=active.upper():
            for who in sorted(set(active.upper())):
                ids=np.sort(np.r_[data[who],data[who.lower()]])
                records.append(voter(x,ids,cal,locked))
        mode,cheap=choose([struct.pack('>8I',*v['votes'])for v in records])
        if t==0:mode=cheap='adaptive'
        train=np.sort(np.concatenate([data[k]for k in active]))
        p,k,packet=fit(x,train,te,locked,mode)
        if locked is None:locked=k
        out.append(p)
        episodes.append(dict(active=active,mode=mode,cheap=cheap,local=records,search=packet))
        print(f,t,mode,cheap,file=sys.stderr,flush=True)
    # Labels and outer duplicate strata are used for evaluation only.
    strata=intervals(tr,te,corpus,starts,word_keys(corpus,pilot))
    for row,p in zip(episodes,out):
        full=np.full(N,-1);full[te]=p
        row['measured']={key:metrics(full,ids) for key,ids in strata.items()}
    return dict(fold=f,calibration=len(cal),episodes=episodes)

def run(tau):
    corpus=Corpus(tau)
    starts=endpoints(tau)
    logs=[run_one(corpus,starts,f)for f in FOLDS]
    pins=[D/'design.md',D/'choose.py',R/'drift/drift.py',R/'split/learn.py',R/'split/quant.py',
          R/'views/words.py',R/'views/prefix.py']
    return dict(pins={p.name:sha(p.read_bytes()) for p in pins},logs=logs)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
