"""TRAIN only. Separate aggregate constraints, trajectory and observation audits."""
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
import json,sys,random
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from train_ceiling import TRAIN,build,ceiling,digest,LOCAL

def exact_group(d):
    """Maximize population gain with every group delta >=0. d[address][group] is a signed change."""
    d={k:{i:v for i,v in col.items()if v}for k,col in d.items()}
    totals={k:sum(col.values())for k,col in d.items()}
    active={k for k,col in d.items() if max(col.values(),default=0)>0}
    good={k for k in active if min(d[k].values())>=0}
    def group_score(chosen):
        score=Counter()
        for k in sorted(chosen):score.update(d[k])
        return score
    visited=0
    rejected=0
    best=sum(totals[k]for k in good)
    gates=tuple(sorted(good))
    def rec(selected,domain):
        nonlocal best,gates,visited,rejected
        visited+=1
        while True:
            partial=group_score(selected)
            optimistic=partial.copy()
            for k in domain:
                for i,v in d[k].items():
                    if v>0:optimistic[i]+=v
            if min(optimistic.values(),default=0)<0:return
            exclude={k for k in domain if any(v<0 and optimistic[i]+v<0 for i,v in d[k].items())}
            include={k for k in domain if any(v>0 and optimistic[i]-v<0 for i,v in d[k].items())}
            if include&exclude:return
            if not include and not exclude:break
            rejected+=len(exclude)
            domain=domain-include-exclude
            selected=selected|include
        top=selected|{k for k in domain if totals[k]>0}
        upper=sum(totals[k]for k in top)
        if upper<=best:return
        optimum=group_score(top)
        if min(optimum.values(),default=0)>=0:
            best,gates=upper,tuple(sorted(top))
            return
        i=min(optimum,key=lambda j:(optimum[j],j))
        # To repair the most deficient group at least one variable there must change.
        k=max((k for k in domain if d[k].get(i)),key=lambda k:(abs(d[k][i]),-k))
        rest=domain-{k}
        rec(selected|{k},rest)
        rec(selected,rest)
    rec(good,active-good)
    final=group_score(gates)
    assert min(final.values(),default=0)>=0 and best==sum(final.values())
    return dict(best=best,chosen=gates,calls=visited,forced_exclusions=rejected,
                improved=sum(v>0 for v in final.values()))
def group_opt(rows,level):
    d=defaultdict(Counter)
    for r,y in rows:
        d[r.addr][getattr(r,level)]+=(r.long==y)-(r.short==y)
    summary=exact_group(d)
    chosen=set(summary['chosen'])
    hits=loss=gain=0
    for r,y in rows:
        a=(r.long if r.addr in chosen else r.short)==y
        b=r.short==y
        hits+=a
        loss+=b and not a
        gain+=a and not b
    assert gain-loss==summary['best']
    return dict(summary,correct=hits,gain=gain,loss=loss)

def clause_solver(clauses,banned=0):
    """Each weighted clause is a conjunction of positive/negative selector bits.
    Maximize the number of jointly satisfied conjunctions under forbidden long codes.
    """
    pairs=tuple(sorted((i,j,v) for (i,j),v in clauses.items()if not i&banned))
    pos,neg=defaultdict(int),defaultdict(int)
    for row,(a,b,v) in enumerate(pairs):
        assert not a&b
        for mask,group in ((a,pos),(b,neg)):
            while mask:
                flag=mask&-mask
                group[flag]|=1<<row
                mask^=flag
    conflict=sorted(k for k in pos if neg[k])
    @lru_cache(None)
    def solve(remaining):
        branch=max((( (pos[k]&remaining).bit_count()*(neg[k]&remaining).bit_count(),k)
                    for k in conflict),default=(0,0))
        if branch[0]:
            k=branch[1]
            return max(solve(remaining&~neg[k]),solve(remaining&~pos[k]))
        val,route=0,0
        while remaining:
            bit=remaining&-remaining
            a,b,v=pairs[bit.bit_length()-1]
            val+=v
            route|=a
            remaining^=bit
        return val,route
    best,chosen=solve((1<<len(pairs))-1)
    assert not chosen&banned
    assert best==sum(v for (a,b),v in clauses.items()if chosen&a==a and not chosen&b)
    return dict(best=best,subproblems=solve.cache_info().currsize,
                selected=[k for k in range(chosen.bit_length())if (chosen>>k)&1])
def trajectory(rows):
    grouped=defaultdict(list)
    for r,y in rows:grouped[r.entity].append((r,y))
    clauses=Counter()
    fail=conflict=old=all_long=0
    forbid_old=forbid_rows=0
    for seq in grouped.values():
        plus=minus=0
        possible=True
        for r,y in seq:
            if r.short!=y and r.long!=y:possible=False
            if r.short!=y and r.long==y:plus|=1<<r.addr
            if r.short==y and r.long!=y:minus|=1<<r.addr
        forbid_rows|=minus
        if all(r.short==y for r,y in seq):
            old+=1
            forbid_old|=minus
        all_long+=all(r.long==y for r,y in seq)
        if not possible:fail+=1
        elif plus&minus:conflict+=1
        else:clauses[plus,minus]+=1
    return dict(n=len(grouped),short=old,long=all_long,unsupported=fail,contradictory=conflict,
                per_row_flexible=len(grouped)-fail,per_track_table=sum(clauses.values()),
                common=clause_solver(clauses),protect_short_tracks=clause_solver(clauses,forbid_old),
                protect_short_rows=clause_solver(clauses,forbid_rows))
def collisions(rows):
    labels=defaultdict(set)
    groups=defaultdict(set)
    trajectories=defaultdict(set)
    for r,y in rows:
        labels[r.prefix].add(y)
        groups[r.prefix].add(r.group)
        trajectories[r.group,r.prefix[1]].add(r.entity)
    bad={i for i in labels if len(labels[i])>1}
    return dict(same_text_name_time_distinct_labels=len(bad),
        multiple_paragraphs=sum(len(groups[i])>1 for i in bad),
        one_paragraph=sum(len(groups[i])==1 for i in bad),
        duplicate_name_groups=sum(len(v)>1 for v in trajectories.values()),
        duplicate_name_rows=sum(len(v)for v in trajectories.values()if len(v)>1))

def test():
    rng=random.Random(771600)
    trials=300
    for _ in range(trials):
        n=rng.randint(1,8)
        groups=rng.randint(1,6)
        changes={j:{g:rng.randint(-2,3) for g in range(groups)}for j in range(n)}
        def score(mask):
            cols=[sum(changes[j][g]for j in range(n)if mask>>j&1)for g in range(groups)]
            return sum(cols)if min(cols)>=0 else -1
        assert exact_group(changes)['best']==max(score(m)for m in range(1<<n))
        clauses=Counter()
        for _ in range(30):
            a,b=rng.randrange(1<<n),rng.randrange(1<<n)
            clauses[a,b&~a]+=1
        banned=rng.randrange(1<<n)
        z=clause_solver(clauses,banned)
        check=max(sum(v for (a,b),v in clauses.items()if m&a==a and not m&b)
                  for m in range(1<<n)if not (m&banned))
        assert z['best']==check
    return trials
def run(root,data):
    rows,initial,meta=build(root,data)
    out=dict(training=TRAIN,source=digest(Path(__file__).read_bytes()),base=digest((HERE/'train_ceiling.py').read_bytes()),
             trials=test(),metadata=meta)
    shared=rows[0]+rows[1]
    out['pooled']=ceiling(shared,lambda r:r.addr)
    out['shared_paragraph']=group_opt(shared,'group')
    for name,post,init in zip(('causal','retro'),rows,initial,strict=True):
        both=post+init
        out[name]=dict(conflicts=collisions(post),paragraph=group_opt(post,'group'),
            trajectory_min=group_opt(post,'entity'),post_trajectory=trajectory(post),
            full_trajectory=trajectory(both),combined=ceiling(both,lambda r:r.addr))
    return out
if __name__=='__main__':print(json.dumps(run(*map(lambda p:Path(p).resolve(),sys.argv[1:])),sort_keys=True,separators=(',',':')))
