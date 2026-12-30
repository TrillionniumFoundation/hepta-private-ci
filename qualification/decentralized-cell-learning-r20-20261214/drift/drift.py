"""Reproducible arrival/withdrawal in public simulated account-source blocks."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
SPLIT=ROOT.parent/'split'
if not SPLIT.exists():SPLIT=ROOT.parent/'cand_split20'
sys.path.insert(0,str(SPLIT))
from learn import *
from quant import local,bounded
from words import word_keys,alias
from collections import Counter
import gc

ORDER=('A','Aa','AaBb','AaBbCc','ABC','AaBbCc','AaCc','Aa','A')
FOLDS=(0,6,12,18)

def intervals(tr,te,corpus,starts,keys):
    ok=np.ones(N,bool)
    bad_now=np.zeros(N,bool)
    for v in d.prefix,alias:
        ok&=~np.isin(v,v[tr])
    for k,(v,valid) in enumerate([*corpus.masks,(keys[0],np.ones(N,bool)),(keys[1],corpus.masks[1][1])]):
        clash=valid&np.isin(v,v[tr[valid[tr]]])
        ok&=~clash
        if k%2==0:bad_now|=clash
    end=np.maximum.accumulate(np.where(bad_now,ALL,-1))
    strict=ok&(end<starts)
    return dict(all=te,clean=te[ok[te]],past=te[strict[te]])

def partition(f):
    t=f//5;k=f%5
    te=np.flatnonzero((d.source==t)&(d.fold==k))
    tr=np.flatnonzero((d.source!=t)&(d.fold!=k))
    assert not np.intersect1d(d.owner[tr],d.owner[te]).size
    assert not np.intersect1d(d.source[tr],d.source[te]).size
    # Accounts are in a fixed evaluation roster. Order ignores their labels.
    own=np.unique(d.owner[tr])
    core=np.random.default_rng((20261214,f)).permutation(own)[:24]
    mask=np.isin(d.owner[tr],core)
    shards={}
    for i,name in enumerate('ABC',1):
        pick=d.source[tr]==(t+i)%4
        shards[name]=tr[mask&pick];shards[name.lower()]=tr[~mask&pick]
        assert len(np.unique(d.owner[tr[pick]]))==len(own)
    assert np.array_equal(np.sort(np.concatenate(list(shards.values()))),tr)
    return tr,te,shards

def profile(matrices,bits,q,locked,start):
    x,y,g,c,a,w=matrices
    assert locked is None or locked in bits[1]
    modes=dict(adaptive=start,locked=start if locked is None else locked,confirm=47)
    pred={'shared':(q@w).argmax(1)}
    solved={}
    for name,k in modes.items():
        if k not in solved:
            j=int(np.flatnonzero(bits[1]==k)[0])
            b=bits[0][:,j]
            shared,diff,frozen,gain0,gain,high,cy=solve_gate(x,y,b,g,c,a,w)
            col=k+int(k>=61)
            z=(q[:,col].toarray().ravel()>0)
            s=service(q,z,shared,diff)
            solved[k]=(s.argmax(1),z,np.vstack((shared,diff)),gain0,gain)
        pred[name]=solved[k][0]
    _,route,coeff,r0,r1=solved[start]
    return pred,route,coeff,r0,r1

def step(active,g,c,shards,lang,test,locked,returning):
    def inp(ids):
        return csr_matrix(np.column_stack((d.X[ids],np.ones(len(ids)),lang[ids,:512])))
    ids=np.sort(np.concatenate([shards[name]for name in active]))
    x=inp(ids);y=d.Y[ids];q=inp(test)
    err=[float(np.abs(v-b).max())for v,b in zip((g,c),stats(x,y))]
    assert max(err)<1e-8
    a=factor(plus(g,2));w=apply(a,c)
    bits,ok,count=feasible(x,d.owner[ids])
    sources=sorted(set(d.source[ids]))
    record=dict(active=active,rows=len(ids),owners=len(np.unique(d.owner[ids])),
        sources=len(sources),candidates=len(ok),audit_return=returning)
    if returning:
        gains=score(x,y-x@w,bits,g)
        j=int(gains.argmax())
        reference=gains[j]
    else:
        residual=y-x@w
        mats=[]
        for s in sources:
            mask=d.source[ids]==s
            mats.append(local(x[mask],residual[mask],bits[mask]))
        j,receipt=bounded(mats,g)
        reference=receipt['gain']
        record['search']=receipt
        del mats
    gate=int(ok[j])
    pred,route,coeff,r0,r1=profile((x,y,g,c,a,w),(bits,ok),q,locked,gate)
    assert abs(r0-reference)<1e-5
    record.update(gate=gate_type(gate),gain=round(r0,6),refit=round(r1,6))
    return gate,(pred,route,coeff),record

def run_one(f,corpus,starts):
    tr,te,data=partition(f)
    pilot=data['A']
    lang=corpus.lexical(pilot)
    # No test-input matches are used to choose a fit or change the training set.
    cache={};prior_gate={}
    g=np.zeros((P,P));c=np.zeros((P,K))
    last='';locked=None
    runs=[];events=[];oldgate=None
    for ix,state in enumerate(ORDER):
        diff=set(state)^set(last)
        for label in sorted(diff):
            ids=data[label]
            x=csr_matrix(np.column_stack((d.X[ids],np.ones(len(ids)),lang[ids,:512])))
            h,r=stats(x,d.Y[ids])
            sign=1 if label in state else -1
            g+=sign*h;c+=sign*r
        returning=state in cache
        k,run,info=step(state,g,c,data,lang,te,locked,returning)
        if locked is None:locked=k
        # Record only aggregate role changes. No term, user or prediction goes to disk.
        info.update(iteration=ix,gate_changed=bool(ix and k!=oldgate),locked=(k==locked),
            entered=sum(len(data[z])for z in set(state)-set(last)),
            retired=sum(len(data[z])for z in set(last)-set(state)))
        size=(P*(P+1)//2+P*K)*8
        info['common_bytes']=dict(delta_gram=len(diff)*size,
             W=info['sources']*P*K*8,selected_gram=info['sources']*size)
        if returning:
            prior=cache[state]
            pp,rr,cc=runs[prior]
            assert prior_gate[state]==k
            assert events[prior]['gate']==info['gate']
            assert events[prior]['gain']==info['gain']
            assert np.array_equal(rr,run[1]) and np.max(abs(cc-run[2]))<1e-8
            assert all(np.array_equal(v,run[0][name])for name,v in pp.items())
            info['reproduces']=prior
        else:cache[state]=ix;prior_gate[state]=k
        last=state;oldgate=k
        runs.append(run);events.append(info)
        print(f,ix,state,info['rows'],info['gate'],info['candidates'],file=sys.stderr,flush=True)
        gc.collect()
    # Score labels and perform duplicate-screening only after all nine models freeze.
    sets=intervals(tr,te,corpus,starts,word_keys(corpus,pilot))
    for stage,(item,(pred,route,coeff))in enumerate(zip(events,runs)):
        item['metrics']={}
        for stratum,rows in sets.items():
            indices=np.searchsorted(te,rows)
            assert np.array_equal(te[indices],rows)
            scores={}
            for k,p in pred.items():
                full=np.full(N,-1);full[te]=p
                scores[k]=metrics(full,rows)
            prior,prev_route,prev_coef=runs[max(0,stage-1)]
            scores['changes']=dict(
                path=int((route[indices]!=prev_route[indices]).sum()),
                decision=int((pred['adaptive'][indices]!=prior['adaptive'][indices]).sum()),
                locked_decision=int((pred['locked'][indices]!=prior['locked'][indices]).sum()))
            item['metrics'][stratum]=scores
    return dict(fold=f,events=events)

def sumfields(items):
    if not isinstance(items[0],dict):return int(sum(items))
    return {k:sumfields([r[k]for r in items])for k in items[0]}

def run_drift(tau):
    paths=[ROOT/'drift.py',ROOT/'design.md',SPLIT/'learn.py',SPLIT/'quant.py',V/'words.py',
           V/'prefix.py',V/'sweeps.py',V/'solve.py',V/'evaluate.py']
    pins={p.name:sha(p.read_bytes())for p in paths}
    corpus=Corpus(tau);starts=endpoints(tau)
    logs=[run_one(f,corpus,starts)for f in FOLDS]
    totals=[]
    for ix,state in enumerate(ORDER):
        items=[f['events'][ix]for f in logs]
        t=dict(active=state,metrics=sumfields([r['metrics']for r in items]),
            role_counts=dict(Counter(r['gate']for r in items)),rows=sum(r['rows']for r in items),
            changed=sum(r['gate_changed']for r in items),locked=sum(r['locked']for r in items),
            common=sumfields([r['common_bytes']for r in items]))
        if 'search' in items[0]:
            t['upload']={k:sum(r['search'][k]for r in items)for k in ('exact','total','base','quant')}
        totals.append(t)
    assert pins=={p.name:sha(p.read_bytes())for p in paths}
    return dict(pins=pins,panel=corpus.audit,folds=logs,totals=totals)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run_drift(Path(sys.argv[1])),sort_keys=True,indent=2))
