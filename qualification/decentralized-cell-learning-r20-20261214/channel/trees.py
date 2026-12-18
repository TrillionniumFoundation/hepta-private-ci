"""Exactly optimize a finite message channel and at most two sensor tests."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
from functools import lru_cache
import hashlib,json,sys,tempfile
import numpy as np
D=Path(__file__).resolve().parent
R=D.parent
sys.path.insert(0,str(R/'intent'))
from bottleneck import (Suite,panel,encode,sensors,linear,combo,solutions,compiler,
                        replay,GOALS,T,HERE)
from itertools import product

def leaves(tree):
    return 1 if type(tree)==int else leaves(tree[1])+leaves(tree[2])

def apply(tree,row):
    used=0
    while type(tree)!=int:
        used+=1
        tree=tree[1+row[tree[0]]]
    return tree,used

def route(model,sender,obs):
    codebook,forest=model['book'],model['forest']
    return np.array([apply(forest[codebook[s]],row) for s,row in zip(sender,obs,strict=True)]).T

def learn(sender,obs,score,maxdepth=2,ks=(1,2,3,4,6)):
    assert set(np.unique(obs))<={0,1}
    assert score.shape==(len(obs),6) and maxdepth<=2
    parts=solutions()
    # The sufficient statistic indexes sender class and zero, one or two literal tests.
    # Two different leaves never share a sample.
    n=len(obs)
    m=obs.shape[1]
    lit=np.column_stack((np.ones(n,int),1-obs,obs)).astype(np.int64)
    stat=np.stack([(lit[sender==i].T[:,None,:] * score[sender==i].T[None,:,:])@lit[sender==i] for i in range(6)])
    def key(t):
        return (t[0],-t[1])
    @lru_cache(None)
    def solve(g):
        a=stat[[i for i in range(6) if g>>i&1]].sum(0)
        @lru_cache(None)
        def leaf(l,r):
            h=a[l,:,r]
            j=int(h.argmax())
            return int(h[j]),1,j
        @lru_cache(None)
        def split(l,depth):
            if not depth:return leaf(l,0)
            best=leaf(l,0)
            for bit in range(m):
                i,j=1+bit,1+m+bit
                if l:
                    assert depth==1
                    u,v=leaf(l,i),leaf(l,j)
                else:
                    u,v=split(i,depth-1),split(j,depth-1)
                c=(u[0]+v[0],u[1]+v[1],[bit,u[2],v[2]])
                if key(c)>key(best):best=c
            return best
        return [split(0,d) for d in range(maxdepth+1)]
    best={}
    for p in parts:
        k=int(p.max())+1
        if k not in ks:continue
        choices=[solve(sum(1<<int(i) for i in np.flatnonzero(p==v))) for v in range(k)]
        for d in range(maxdepth+1):
            row=[v[d] for v in choices]
            cost=(sum(v[0] for v in row),-sum(v[1] for v in row))
            if (d,k) not in best or cost>best[d,k][0]:
                best[d,k]=(cost,dict(book=p.tolist(),forest=[v[2] for v in row],
                                      value=cost[0],leaves=-cost[1],depth=d,groups=k))
    for (d,k),(cost,model) in best.items():
        pred,used=route(model,sender,obs)
        assert int(score[np.arange(n),pred].sum())==cost[0] and max(used)<=d
        assert sum(map(leaves,model['forest']))==-cost[1]
        for e,h in ((d-1,k),(d,k-1),(d,4 if k==6 else 0)):
            if (e,h) in best:assert best[e,h][0][0]<=cost[0]
    return {f'{k}x{d}':v for (d,k),(_,v) in best.items()}

def evalrow(y,task,dec,used,table):
    # Original and intervention are paired. A bit test can depend on a prior observation.
    out={}
    for m,label in enumerate(('original','joint')):
        r=np.arange(m,len(y),2)
        tab=table[task[r],m,dec[r]]
        out[label]=dict(zip(('success','clean','writes','extra','reads'),map(int,tab.sum(0))))
        out[label].update(correct=int(sum(y[r]==dec[r])),bit_tests=int(used[r].sum()),
                          per_task=np.bincount(task[r],weights=tab[:,1],minlength=114)[74:].astype(int).tolist())
    return out

def send(x,y,tr,te):
    w=linear(x[tr],y[tr]).astype('int64')
    scores=combo(x[te]@w)
    return scores.argmax(1)

def run(s,fn):
    text,task,_,y=panel(s)
    x=np.stack([encode(t) for t in text])
    _,uid=np.unique(x,axis=0,return_inverse=True)
    te=task>=74
    tr=(~te)&~np.isin(uid,uid[te])
    keys=s.groups['train']+s.groups['test']
    obs=np.array([[sensors(s,k,m)[:-1] for m in (False,True)] for k in keys])
    assert obs.shape==(114,2,17)
    assert tr.sum()==200 and te.sum()==640
    hyp=np.full(len(tr),-1)
    folds=[]
    for k in range(5):
        ev=tr&(task%5==k)
        fit=tr&(task%5!=k)&~np.isin(uid,uid[ev])
        assert not set(task[ev])&set(task[fit]) and not set(uid[ev])&set(uid[fit])
        hyp[ev]=send(x,y,fit,ev)
        folds.append(dict(fit=int(fit.sum()),held=int(ev.sum()),fit_labels=np.bincount(y[fit],minlength=6).tolist()))
    assert (hyp[tr]>=0).all()
    table=replay(s,fn).astype('int64')
    u=table[task[tr]].reshape(-1,6,5)
    assert int(u[:,:,2:4].min())>=0 and int(u[:,:,2:4].max())<=14
    radix=len(u)*14+1
    value=(u[:,:,1]*radix-u[:,:,3])*radix-u[:,:,2]
    label=(y[tr].repeat(2)[:,None]==np.arange(6)).astype('int64')
    sensor=obs[task[tr]].reshape(-1,17)
    trees={}
    for arm,src,score in [('terminal',hyp,value),('truth_train',y,value),('classification',hyp,label)]:
        trees[arm]=learn(src[tr].repeat(2),sensor,score)
    # All models are frozen before obtaining test sender decisions.
    query=send(x,y,tr,te).repeat(2)
    expected=y[te].repeat(2)
    cases=task[te].repeat(2)
    visible=obs[task[te]].reshape(-1,17)
    perm=np.random.default_rng(5812).permutation(len(query)//2)
    wrong=query[::2][perm].repeat(2)
    out=dict(folds=folds,train=np.bincount(y[tr]).tolist(),radix=radix,models=trees)
    out['base']=evalrow(expected,cases,query,np.zeros_like(query),table)
    assert out['base']['original']['clean']==253
    for arm in trees:
        for model in trees[arm].values():
            for name,source in [('test',query),('crossed',wrong)]:
                dec,used=route(model,source,visible)
                model[name]=evalrow(expected,cases,dec,used,table)
    return out

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        actor,sha=compiler(sys.argv[2],tmp)(tmp/'actor.so',(T/'evidence/merged.hia').read_bytes())
        assert sha==json.loads((HERE/'evidence/results.json').read_bytes())['machine']
        print(json.dumps(run(Suite(sys.argv[1]),actor),sort_keys=True,separators=(',',':')))
