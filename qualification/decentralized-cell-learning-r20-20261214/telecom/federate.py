"""Exact four-source subset game. Only a simulator task owner may deduplicate trajectories."""
import run
from collections import Counter, defaultdict
from itertools import permutations, combinations
from pathlib import Path
import argparse, json, hashlib, math
from fractions import Fraction
import numpy as np
from world import Suite, ACTIONS, act, observe
from learn import records
from repair import features, fit, predict, execute

def candidates(s,rows):
    owner=defaultdict(lambda:defaultdict(int))
    for r in rows:
        if r['ok']:
            owner[r['i']][tuple(j for j,y in enumerate(r['y']) if y)] |= 1<<r['source']
    result=defaultdict(list)
    trials=actions=0
    for i,bag in sorted(owner.items()):
        k=s.groups['train'][i]
        cache={}
        def trial(seq):
            nonlocal trials,actions
            if seq not in cache:
                w=s.reset(k)
                execute(w,seq)
                cache[seq]=s.score(w,k)
                trials+=1
                actions+=len(seq)
            return cache[seq]
        for seq,src in sorted(bag.items(),key=lambda item:(len(item[0]),item[0])):
            if trial(seq):
                while True:
                    old=seq
                    for j in reversed(seq):
                        alt=tuple(v for v in seq if v!=j)
                        if trial(alt):seq=alt
                    if old==seq:break
                result[i].append((src,[int(j in seq) for j in range(len(ACTIONS))]))
    return result,dict(trials=trials,actions=actions,tasks=len(result))

def moments(x,y):
    # diagonal stores the first moments, final coordinate stores the mass
    u=np.column_stack([x,np.ones(len(x),dtype=np.int64)])
    return np.stack([u.T@(u*col[:,None]) for col in np.column_stack([y,np.ones(len(x),dtype=np.int64)]).T])

def solve(g):
    a=g[:,-1,-1]
    p=g.shape[1]-1
    candidates=[('const',0),('const',1)]
    hits=[np.zeros_like(a),a]
    vals=[(j,b) for j in range(p) for b in (0,1)]
    def single(i,b):
        return g[:,i,-1] if b else a-g[:,i,-1]
    for v in vals:
        candidates.append(('one',v))
        hits.append(single(*v))
    for (i,b),(j,c) in combinations(vals,2):
        if i==j:continue
        h=g[:,i,j]
        if b==0:h=g[:,j,-1]-h
        if c==0:h=single(i,b)-h
        candidates.extend([('and',(i,b),(j,c)),('or',(i,b),(j,c))])
        hits.extend([h,single(i,b)+single(j,c)-h])
    m=np.stack(hits)
    err=a[None,:-1]+m[:,[-1]]-2*m[:,:-1]
    assert np.all(err>=0) and np.all(err<=a[-1])
    return [candidates[j] for j in err.argmin(0)],err.min(0).tolist()

def train_models(s):
    rows=records(s)
    features0=[features(s.goal(k),observe(s.reset(k))) for k in s.groups['train']]
    x=np.array([list(f.values()) for f in features0],np.int64)
    bags,info=candidates(s,rows)
    out={}
    for mode in ('raw','clean'):
        stats={}
        raw=[[r for r in rows if r['ok'] and r['source']==src] for src in range(4)]
        shards=[moments(x[[r['i'] for r in group]],np.array([r['y'] for r in group])) for group in raw]
        for mask in range(16):
            if mode=='raw':
                pairs=[(r['i'],r['y']) for j in range(4) if mask>>j&1 for r in raw[j]]
            else:
                pairs=[(i,next(y for src,y in seq if mask&src))
                         for i,seq in bags.items() if any(src&mask for src,y in seq)]
            ids=[i for i,y in pairs]
            y=np.array([y for i,y in pairs],np.int64).reshape((-1,len(ACTIONS)))
            g=moments(x[ids],y)
            if mode=='raw':
                assert np.array_equal(sum([b for j,b in enumerate(shards) if mask>>j&1],
                                          start=np.zeros_like(g)),g)
            stats[mask]=g
            rules,err=solve(g)
            assert (rules,err)==fit(x[ids],y)
            out[mode+str(mask)]=dict(n=len(ids),error=sum(err),rules=rules)
        # Exercise all insertion orders and all reverse withdrawals. The owner
        # subtracts the old selected row before adding the new selected row.
        writes=0
        for order in permutations(range(4)):
            state=np.zeros_like(stats[0])
            prev=0
            for j in (*order,*reversed(order)):
                cur=prev^(1<<j)
                if mode=='raw':
                    state+=shards[j]*(1 if cur>prev else -1)
                    writes+=1
                else:
                    for i,seq in bags.items():
                        old,new=[next((y for src,y in seq if m&src),None) for m in (prev,cur)]
                        if old!=new:
                            for sign,v in ((-1,old),(1,new)):
                                if v is not None:
                                    state+=sign*moments(x[[i]],np.array([v]))
                                    writes+=1
                assert np.array_equal(state,stats[cur])
                prev=cur
        info[mode+'_row_or_shard_updates']=writes
    info.update(shape=list(g.shape),bytes=int(g.nbytes),masks=16,prefix_checks=384)
    return out,info

def proposal(rules,f):
    if not f['active'] or f['locked']:return ()
    seq=predict(list(f.values()),rules)
    if not f['abroad'] and ACTIONS.index('enable_roaming') in seq:
        seq.remove(ACTIONS.index('enable_roaming'))
    return tuple(seq) if len(seq)<=12 else ()

def score_all(s,m,split):
    counts=defaultdict(Counter)
    calls=0
    patterns=Counter()
    for k in s.groups[split]:
        f=features(s.goal(k),observe(s.reset(k)))
        ref=run.reference(s,k)
        gold=set(ref)-{None}
        seen={}
        for name,obj in m.items():
            seq=proposal(obj['rules'],f)
            if seq not in seen:
                w=s.reset(k)
                execute(w,seq)
                seen[seq]=int(s.score(w,k))
                calls+=1
            ok=seen[seq]
            pred=set(ACTIONS[i] for i in seq)
            counts[name].update(success=ok,clean=int(ok and pred<=gold),
                                extra=len(pred-gold),writes=len(seq),exact=int(None not in ref and pred==gold))
        patterns[''.join(str(seen[proposal(obj['rules'],f)]) for obj in m.values())]+=1
    shapley={}
    for mode in ('raw','clean'):
        for metric in ('success','clean','writes','extra'):
            v=[counts[mode+str(i)][metric] for i in range(16)]
            phi=[sum(Fraction(v[i|1<<j]-v[i],4*math.comb(3,i.bit_count()))
                     for i in range(16) if not i>>j&1) for j in range(4)]
            assert sum(phi)==v[-1]-v[0]
            shapley[mode+'_'+metric]=list(map(str,phi))
    return dict(total=len(s.groups[split]),calls=calls,models=counts,attribution=shapley,
                pattern_order=list(m),patterns=patterns)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('output',type=Path)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    s=Suite(a.repo)
    m,info=train_models(s)
    print(info,flush=True)
    result=dict(training=info,counts={k:[v['n'],v['error']] for k,v in m.items()})
    for split in ('test','extra'):
        result[split]=score_all(s,m,split)
        print(split,result[split]['attribution'],flush=True)
    (a.output/'subsets.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
