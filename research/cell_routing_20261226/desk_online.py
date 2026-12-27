"""Trajectory commit barriers, single-presentation BP and support-aware deletion."""
from itertools import permutations

import numpy as np

from desk_cell import design,spread
from desk_panel import digest,require
from desk_train import (Adam,Inverse,LABELS,ORDER,TEST,counts,direct,encode,grade,pick,solve)

ONLINE = ("inverse","rebuild","one_pass")


def commit(x,batches,mode):
    # No held phrase or reward is consulted by the trainer.
    require(mode in ONLINE,"algorithm")
    n = np.zeros(30,dtype=np.int64)
    y = np.zeros((30,5),dtype=np.int64)
    state = Inverse(x.shape[1]) if mode=="inverse" else Adam(x.shape[1]) if mode=="one_pass" else None
    for _,events in batches:
        for j,a in events:
            if mode=="one_pass":
                state.step(x[j:j+1],LABELS[a:a+1],1,1)
            elif mode=="inverse":
                state.step(x[j],a)
            else:
                n[j]+=1
                y[j,a]+=1
        yield state if mode=="one_pass" else state.w if mode=="inverse" else solve(x,n,y)


def final(x,batches,mode):
    state = None
    for state in commit(x,batches,mode):
        pass
    return state


def crosscheck(features,batches):
    x = features[:30]
    from desk_train import score
    streams = [commit(x,batches,m) for m in ONLINE]
    peak = changes = ties = 0
    history = []
    for i,(inv,full,bp) in enumerate(zip(*streams,strict=True)):
        n,y = counts(batches[:i+1],7)
        truth = direct(features,n,y)
        projected = features@inv
        repeated = features@full
        err = float(max(np.abs(projected-truth).max(),np.abs(repeated-truth).max()))
        peak = max(peak,err)
        require(err<1e-9,"every commit")
        correct = pick(truth[TEST])
        changes+=int(np.sum(pick(projected[TEST])!=correct)+np.sum(pick(repeated[TEST])!=correct))
        top = np.sort(truth[TEST],axis=1)
        ties+=int(np.sum(top[:,-1]-top[:,-2]<1e-10))
        online = pick(score(bp,features[TEST]))
        history.append([correct.tolist(),online.tolist()])
    return dict(commits=len(history),peak=peak,changed=changes,near_ties=ties,actions=digest(history),
                final=[grade(x) for x in history[-1]],
                one_pass_same=sum(a==b for a,b in history),
                differing_predictions=sum(x!=y for a,b in history for x,y in zip(a,b,strict=True)))


def learn_again(batches,controls):
    phrase,route,_,_ = design()
    rules = {}
    for who in range(8):
        data = [None]*len(ORDER)
        for j,f,p,y in batches:
            if who&f:
                data[j] = (list(p),list(y))
        _,metadata = spread(phrase,route,data,ORDER)
        rule = metadata["chosen"]
        if who:
            require(rule==controls[str(who)][0],"routing after withdrawal")
        rules[who] = [rule,metadata["ties"],sum(s is not None for s in data)]
    return rules


def withdrawal(features,groups,rules,key,saved):
    # Keep the full-data orientation fixed for the downdate, refit after routing changes.
    fixed = rules[7][0]
    batches = groups[fixed]
    x = features[:30]
    states = {}
    min_den = 1.0
    diff = 0
    touched = []
    for ordering in permutations((1,2,4)):
        op = Inverse(x.shape[1])
        for _,events in batches:
            for i,a in events:
                op.step(x[i],a)
        alive = 7
        for teacher in ordering:
            mask = alive^teacher
            removed = [(f,e) for f,e in batches if f&alive and not f&mask]
            for _,events in reversed(removed):
                for i,a in reversed(events):
                    d = op.step(x[i],a,-1)
                    min_den = min(min_den,d)
            n,y = counts(batches,mask)
            ref = direct(features,n,y)
            observed = features@op.w
            diff = max(diff,float(np.abs(observed-ref).max()))
            require(diff<1e-8 and np.array_equal(pick(observed),pick(ref)),"fixed route")
            learned = rules[mask][0]
            n2,y2 = counts(groups[learned],mask)
            updated = pick(direct(features,n2,y2))
            if mask:
                require(encode(updated,learned)==saved[f"{mask}/{key}"][0],"relearned route")
            if learned!=fixed:
                require(mask==0 and not n.any(),"unexpected orientation")
            same = pick(observed)
            info = [int(n.sum()),learned,int(np.sum(same!=updated)),grade(same[TEST])]
            require(states.setdefault(mask,info)==info,"removal order")
            touched.append([alive,mask,len(removed),sum(len(e) for _,e in removed)])
            alive = mask
        require(np.max(np.abs(op.w))<1e-8 and
                np.max(np.abs(op.P-np.eye(x.shape[1])/4))<1e-8,"zero data")
    return dict(states=states,max_score_error=diff,min_denominator=min_den,events=touched)
