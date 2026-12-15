"""Rebuild two first heads from the archive and check the dispatch and net-value bounds."""
from collections import defaultdict
from fractions import Fraction as Q
from itertools import product
import csv, hashlib, io, json, os, sys
from pathlib import Path
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
from scipy.linalg import solve

HERE=Path(__file__).resolve().parent
root=HERE.parents[1]/'decentralized-cell-learning-r13-20261212'
if not root.exists():root=HERE.parent/'r13'
src=root/'wsp'/'cases.npz'
assert hashlib.sha256(src.read_bytes()).hexdigest()=='118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9'
with np.load(src) as f:
    X=f['X']
    y,owner,source,fold,prefix=f['Z'].T
alias=np.unique(X,axis=0,return_inverse=True)[1]
Y=np.eye(27)[y]
N=len(y)


def first_pair(train,held):
    result = [np.empty((len(held),27)) for _ in range(2)]
    li,ri=np.triu_indices(61,1)
    for bit in (0,1):
        u=train[X[train,47]==bit]
        v=np.where(X[held,47]==bit)[0]
        t=np.empty((len(li),27))
        for j in range(27):
            a=X[u[y[u]==j]].astype(float)
            t[:,j]=(a.T@a)[li,ri]
        score=(((t+1)/(27+t.sum(1)[:,None])-Y[u].mean(0))**2*t).sum(1)
        rank=np.argsort(-score,kind='stable')
        for i in range(2):
            ids=rank[i:194:2]
            def design(rows):
                z=X[rows]
                return np.column_stack((z,np.ones(len(z)),z[:,li[ids]]*z[:,ri[ids]]))
            a=design(u)
            w=solve(a.T@a+4*np.eye(159),a.T@Y[u],assume_a='pos')
            result[i][v]=design(held[v])@w
    return result


def optimal(groups,quota):
    # Exact fixed-quota prefix optimization by max-plus convolution.
    bad=-10**8
    current=np.full(quota+1,bad,dtype=int)
    current[0]=0
    for g in groups:
        extra=np.cumsum(g[:quota],dtype=int)
        new=current.copy()
        for j,z in enumerate(extra,1):
            new[j:]=np.maximum(new[j:],current[:-j]+z)
        current=new
    assert current[quota]>bad//2
    return int(current[quota])


def small():
    cases=0
    for flat in product((-2,-1,0,1,2),repeat=4):
        groups=[flat[:2],flat[2:3],flat[3:]]
        for k in range(5):
            values=[sum(sum(g[:n]) for g,n in zip(groups,choice))
                for choice in product(range(3),range(2),range(2)) if sum(choice)==k]
            assert optimal(groups,k)==max(values)
            cases+=1
    return cases


def validate_head(z,held,q,table,arm,actual,seed,f):
    pred=z.argmax(1)
    top=np.sort(z,axis=1)
    gap=top[:,-1]-top[:,-2]
    cell=(pred==0)*5+X[held,47]*10+sum((gap>=b).astype(int) for b in (.1,.2,.35,.5))
    assert np.array_equal(pred,actual)
    if arm=='random':
        picked=np.random.default_rng(131*f+seed).permutation(len(held))[:q]
    elif arm=='margin':
        picked=np.argsort(gap,kind='stable')[:q]
    else:
        metric='hit' if arm=='hit' else 'net'
        n=sum(a['n'] for a in table.values())
        total=sum(a[metric] for a in table.values())
        est={j:Q(a[metric]*n+64*total,(a['n']+64)*n) for j,a in table.items()}
        order=sorted(range(len(held)),key=lambda i:(-est[cell[i]],gap[i],i))[:q]
        price={'positive':0,'cost05':Q(1,20),'cost20':Q(1,5)}.get(arm)
        picked=[i for i in order if price is None or est[cell[i]]>price]
    mask=np.zeros(len(held),bool)
    mask[picked]=True
    return mask,cell,gap


def task_scores(pred,target):
    return (pred==target).astype(int)-((pred!=0)&(target==0)).astype(int)


def check():
    report=json.loads((HERE/'results.json').read_text())
    names=report['label_order']
    seeds=report['seeds']
    with np.load(HERE/'decisions.npz') as data:
        answers=data['chosen']
        calls=np.unpackbits(data['calls'],axis=2,count=N)
    assert hashlib.sha256(answers.tobytes()+calls.tobytes()).hexdigest()==report['decisions_sha256']
    assert answers.shape==calls.shape==(len(names),len(seeds),N)
    for j,name in enumerate(names):
        for k,o in enumerate(answers[j]):
            hit=o==y
            ht,active,err,net,_,count,_=report['metrics'][name]['by_seed'][k]
            assert ht==hit.sum() and active==(hit&(y!=0)).sum()
            assert err==((o!=0)&(y==0)).sum() and net==ht-err
            assert count==calls[j,k].sum()
    all_tables=defaultdict(dict)
    for row in csv.DictReader((HERE/'cells.csv').open()):
        key=(int(row['fold']),int(row['seed']),row['first'])
        all_tables[key][int(row['cell'])]={k:int(row[k]) for k in ('n','hit','net')}
    out=[]
    for f in range(20):
        s,h=divmod(f,5)
        mask=(source==s)&(fold==h)
        held=np.flatnonzero(mask)
        tr=np.flatnonzero((source!=s)&(fold!=h)&~np.isin(prefix,prefix[held])&~np.isin(alias,alias[held]))
        for u in (source,owner,prefix,alias):
            assert not set(u[tr])&set(u[held])
        pair=first_pair(tr,held)
        q=len(held)//3
        for j,seed in enumerate(seeds):
            preds={m:answers[i,j,held] for i,m in enumerate(names)}
            hops={m:calls[i,j,held].astype(bool) for i,m in enumerate(names)}
            for mode in ('gate','margin','hit','random','cost05','cost20','positive','reverse_gate'):
                side=int(mode=='reverse_gate')
                head='b' if side else 'a'
                table=all_tables[f,seed,head]
                assert len(table)==20 and sum(a['n'] for a in table.values())==len(tr)
                chosen,groups,gap=validate_head(pair[side],held,q,table,mode,preds[head],seed,f)
                assert np.array_equal(chosen,hops[mode]),(f,seed,mode)
                stage='reverse' if side else 'serial'
                assert np.array_equal(np.where(chosen,preds[stage],preds[head]),preds[mode])
            for mode in ('avg','cut','miswire','add'):
                gate='gate_'+mode
                assert np.array_equal(hops[gate],hops['gate'])
                assert np.array_equal(preds[gate],np.where(hops[gate],preds[mode],preds['a']))
            _,cell,gap=validate_head(pair[0],held,q,all_tables[f,seed,'a'],'gate',preds['a'],seed,f)
            delta=task_scores(preds['serial'],y[held])-task_scores(preds['a'],y[held])
            blocks=[]
            for r in range(20):
                idx=np.flatnonzero(cell==r)
                idx=idx[np.argsort(gap[idx],kind='stable')]
                for mode in ('gate','margin','hit'):
                    assert all(v>=w for v,w in zip(hops[mode][idx],hops[mode][idx][1:]))
                if len(idx):blocks.append(delta[idx])
            actual=int(delta[hops['gate']].sum())
            order_bound=optimal(blocks,q)
            hindsight=int(np.sort(delta)[-q:].sum())
            assert actual<=order_bound<=hindsight<=2*q
            out.append(dict(fold=f,seed=seed,quota=q,gate=actual,margin=int(delta[hops['margin']].sum()),
                            random=int(delta[hops['random']].sum()),prefix=order_bound,any=hindsight,
                            strictly_better=int((delta>0).sum()),strictly_worse=int((delta<0).sum())))
    text=io.StringIO()
    writer=csv.DictWriter(text,fieldnames=out[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(out)
    summary=dict(allocation_sha256=hashlib.sha256((HERE/'allocation.md').read_bytes()).hexdigest(),
                 exhaustive=small(),fits=len(out),sums={k:sum(r[k] for r in out) for k in list(out[0])[2:]})
    return {'bounds.csv':text.getvalue(),'bounds.json':json.dumps(summary,indent=2,sort_keys=True)+'\n'}


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    for name,text in check().items():
        p=HERE/name
        if '--write' in sys.argv:p.write_text(text)
        else:assert p.read_text()==text
    print('verified received control tables, first heads, paid calls and prefix bounds')
