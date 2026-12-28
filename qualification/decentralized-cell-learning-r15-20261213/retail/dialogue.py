"""Online frequency edits. Enumerate synthetic answer noise analytically and by exact paths."""
from collections import Counter, defaultdict
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import sys

from questions import tokens
from student import HERE,REASONS,SOURCES,toolkit,owner,pending,text,logs,writes,simulator

def label(d,k):
    return 0 if d.get(k) not in REASONS else 1+REASONS.index(d[k])

def first(mode,seen,t,i):
    # weights use only sources from accounts that have already been processed
    if mode=='keep':
        return 0
    if mode=='reason':
        return 1+t[1]
    if mode=='uniform':
        return i%3
    votes=Counter({0:1,1:1,2:1})
    for h,v in seen.items():
        if h[0]!=t[0]:
            continue
        m=2**sum(a==b for a,b in zip(h[1:],t[1:]))
        for k,n in v.items():
            votes[k]+=m*n
    return max(range(3),key=lambda k:votes[k])

def probabilities(guess,y,e):
    # ask "is class A right?", if not, "which of B,C?".
    rest=[k for k in range(3) if k!=guess]
    p_yes=1-e if guess==y else e
    true_for_B=(y==rest[0])
    # For a contradictory follow-up after a false no, model a default of C.
    p_B=1-e if true_for_B else e
    return {guess:p_yes,rest[0]:(1-p_yes)*p_B,rest[1]:(1-p_yes)*(1-p_B)}

def one(guesses,target,e):
    info=[probabilities(a,b,e) for a,b in zip(guesses,target)]
    p_exact=p_keep=F(1)
    questions=F(0)
    for guess,y,p in zip(guesses,target,info):
        assert sum(p.values())==1
        p_exact*=p[y]
        p_keep*=p[0]
        questions+=2-p[guess]
    # Ask a final independent confirmation on every nonempty proposal.
    correct=p_keep*int(not any(target))+p_exact*(1-e)*int(any(target))+(1-p_keep)*(1-e)*int(not any(target))
    wrong_yes=(1-p_keep-p_exact*int(any(target)))*e
    return (p_exact,questions,correct,questions+1-p_keep,wrong_yes)

def check():
    for n in range(1,4):
        for y in itertools.product(range(3),repeat=n):
            for g in itertools.product(range(3),repeat=n):
                e=F(1,10)
                probs=[probabilities(a,b,e) for a,b in zip(g,y)]
                result=[F(0)]*5
                for z in itertools.product(range(3),repeat=n):
                    p=F(1)
                    for k,a in enumerate(z):
                        p*=probs[k][a]
                    q=sum(1+(a!=b) for a,b in zip(g,z))
                    result[0]+=p*(y==z)
                    result[1]+=p*q
                    result[3]+=p*(q+bool(any(z)))
                    if not any(z):
                        result[2]+=p*(not any(y))
                    else:
                        yes=1-e if z==y else e
                        result[2]+=p*(yes*(z==y)+(1-yes)*int(not any(y)))
                        result[4]+=p*yes*(z!=y)
                assert one(g,y,e)==tuple(result)

def main(repo,dest):
    check()
    db,tasks,Tool=toolkit(repo)
    archives,_=logs(repo,tasks)
    groups=defaultdict(list)
    for t in tasks:
        u=owner(db,t)
        groups[u].append(t)
    output={}
    for seed in range(12):
        order=sorted(groups,key=lambda u:hashlib.sha256((str(seed)+'/'+str(u)).encode()).digest())
        history=defaultdict(Counter)
        schedules=defaultdict(list)
        for u in order:
            batches=[]
            for t in groups[u]:
                ids=tuple(pending(db,u))
                h=tokens(text(t))
                if not h[0] or not ids:
                    for mode in ['keep','reason','uniform','online']:
                        schedules[mode].append(((),tuple(),int(not writes(t))))
                    continue
                # Lock guesses for every policy before inspecting the requested cancellation subset.
                guesses={mode:tuple(first(mode,history,h,i) for i in range(len(ids)))
                         for mode in ['keep','reason','uniform','online']}
                target=tuple(label(dict(writes(t)),k) for k in ids)
                if seed==0:
                    truth=simulator(db,Tool,u,writes(t))
                for mode,g in guesses.items():
                    schedules[mode].append((g,target,1))
                    if seed==0:
                        replies=[next(a for a,p in probabilities(b,y,F(0)).items() if p==1)
                                 for b,y in zip(g,target)]
                        commands=[(k,REASONS[a-1]) for k,a in zip(ids,replies) if a]
                        assert simulator(db,Tool,u,commands)==truth
                batches.append((h,t['id'],ids))
            for h,key,ids in batches:
                for src in SOURCES:
                    for reward,actions in archives[key,src]:
                        history[h].update(label(dict(actions),k) for k in ids)
        for mode,rows in schedules.items():
            for e in [F(0),F(1,100),F(1,20),F(1,10),F(1,5)]:
                values=[one(g,y,e) if supported else (0,0,0,0,0) for g,y,supported in rows]
                r=list(map(sum,zip(*values)))
                out=output.setdefault(mode,{}).setdefault(str(e),[])
                out.append([float(x) for x in r])
    # For m slots the saturated three-way code pays m plus the errors in first guesses.
    stats={}
    for mode,levels in output.items():
        stats[mode]={}
        for e,arr in levels.items():
            stats[mode][e]=dict(zip(('before_correct','before_q','after_correct','after_q','bad_confirmed_tasks'),
                       [dict(low=min(col),mean=sum(col)/len(col),high=max(col)) for col in zip(*arr)]))
        print(mode,stats[mode]['0']['before_q'],stats[mode]['1/20']['after_correct']['mean'])
    (dest/'dialogue.json').write_text(json.dumps(stats,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main(sys.argv[1],Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
