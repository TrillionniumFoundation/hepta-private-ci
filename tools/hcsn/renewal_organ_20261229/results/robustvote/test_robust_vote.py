"""Synthetic arrangements. No corpus, labels, prediction files, or services."""
import json
import sys
from pathlib import Path
from itertools import combinations,product
from collections import Counter
from random import Random
from time import process_time_ns
sys.path.insert(0,str(Path(__file__).resolve().parent))
from robust_vote import Guard


def check(flag):
    if not flag:
        raise ArithmeticError('mismatch')


def ranked(keys):
    return [(k,1000-i) for i,k in enumerate(keys)]


def worst(events,r,n,q):
    # Independent enumeration by membership. A committee loses if enough
    # members are corrupted, including ties of the corrected majority.
    return max(sum(w for members,w in events if len(members.intersection(bad))>=q)
               for bad in combinations(range(n),r))


def small():
    rng=Random(491391)
    tests=exact=approx=alternative=instances=0
    # Two to five committees drawn from each small universe, including
    # duplicates, arbitrary multiplicities and multiple frozen labels.
    for n in range(1,9):
        for r in range(n+1):
            for s in range(1,min(n,5)+1):
                for mode in ('support','majority','unanimity'):
                    q={'support':s,'majority':(s+1)//2,'unanimity':1}[mode]
                    for groups in (1,2):
                        if groups==2 and 2*s>n:
                            continue
                        cls={k:k%groups for k in range(n)}
                        g=Guard(cls,5000,errors=r,mode=mode,quorum=s)
                        h=Guard(cls,5000,errors=r,mode=mode,quorum=s,exact_limit=0)
                        events=[]
                        instances+=1
                        for i in range(6):
                            pool=list(range(rng.randrange(groups),n,groups))
                            subset=rng.sample(pool,s)
                            w=rng.randrange(1,5)
                            events.append((set(subset),w))
                            for op in g,h:
                                receipt=op.offer(ranked(subset),copies=w)
                                check(receipt['accept'])
                            opt=worst(events,r,n,q)
                            tests+=1
                            check(g.upper==opt and h.upper>=opt)
                            exact+=int(h.upper==opt)
                            approx+=int(h.upper>opt)
                            for op in g,h:
                                witness=op.certificate()
                                if witness['exact']:
                                    check(op.damage(witness['matching_set'])==opt)
                                    alternative+=1
        # Single-label exhaustive two-committee patterns up to six keys.
    columns=0
    for n in range(1,7):
        for s in range(1,n+1):
            picks=list(combinations(range(n),s))
            for a,b in product(picks,repeat=2):
                for r in range(n+1):
                    guard=Guard({i:0 for i in range(n)},3,quorum=s,errors=r)
                    guard.offer(ranked(a))
                    guard.offer(ranked(b),copies=2)
                    check(guard.upper==worst([(set(a),1),(set(b),2)],r,n,(s+1)//2))
                    columns+=1
    return dict(instances=instances,prefixes=tests,forced_large_tight=exact,
                forced_large_loose=approx,attaining_checks=alternative,
                exhaustive_committee_pairs=columns)


def frozen(votes,rows,s,mode,cap=38,r=10):
    op=Guard(votes,cap,quorum=s,mode=mode,errors=r)
    outcomes=Counter()
    for row in rows:
        z=op.offer(ranked(row))
        outcomes[z['reason']]+=1
    proof=op.certificate()
    return dict(total=len(rows),used=op.accepted,worst=op.upper,
                attained=proof['exact'],outcomes=dict(outcomes))


def single_cap(rows,votes,cap=38):
    # Stronger baseline than always taking the first ID. Each key can be
    # assigned at most floor(cap/10) uses. Use the earliest admissible one.
    usage=Counter()
    changed=0
    for row in rows:
        for key in row:
            if usage[key]<cap//10:
                usage[key]+=1
                changed+=int(key!=row[0])
                break
    worst_sum=sum(sorted(usage.values(),reverse=True)[:10])
    check(worst_sum<=cap and set(usage)<=set(votes))
    return dict(total=len(rows),used=sum(usage.values()),worst=worst_sum,changed_key=changed)


def panel(votes,rows,s):
    return dict(first=frozen(votes,rows,1,'majority'),limited_single=single_cap(rows,votes),
        corrected_majority=frozen(votes,rows,s,'majority'),
        all_corrupted=frozen(votes,rows,s,'support'),
        recheck_unanimous=frozen(votes,rows,s,'unanimity'))


def finite_field():
    # Every block contains the same high scoring key, plus 12 independent
    # coordinates in a finite field. All keys have the same proposed label.
    votes={i:(0,3) for i in range(375)}
    rows=[[0]+[1+31*j+(a*j+b)%31 for j in range(12)]
          for a,b in (divmod(t,31) for t in range(768))]
    masks=[sum(1<<i for i in r) for r in rows]
    overlap=max((a&b).bit_count() for a,b in combinations(masks,2))
    check(overlap==2 and len(set(masks))==768)
    result=panel(votes,rows,13)
    for mode,B in [('majority',1),('support',0)]:
        strict=frozen(votes,rows,13,mode,cap=B)
        check(strict['used']==768 and strict['worst']==B and strict['attained'])
        result['strict_'+mode]=strict
    check(result['first']['used']==38)
    result['max_intersection']=overlap
    result['balanced_single_lower_768']=10*(768//375)+min(10,768%375)
    return result


def classes():
    # 32 classes of size eight and 17 classes of size seven.
    votes={k:(k%49,2) for k in range(375)}
    rng=Random(61701)
    rows=[]
    for i in range(768):
        group=i%49
        pool=list(range(group,375,49))
        rows.append([pool[0]]+rng.sample(pool[1:],len(pool)-1))
    result=panel(votes,rows,7)
    check(result['corrected_majority']['worst']==32 and result['corrected_majority']['used']==768)
    check(result['all_corrupted']['worst']==16 and result['all_corrupted']['used']==768)
    mixed=[r[:3]+[(r[0]+1)%49]+r[3:] if i%5==0 else r for i,r in enumerate(rows)]
    result['different_labels']=frozen(votes,mixed,7,'majority')
    burst=[list(range(0,375,49)) for _ in range(768)]
    result['one_small_label']=frozen(votes,burst,7,'majority')
    check(result['one_small_label']['used']==38)
    return result


def changes():
    # A fixed contamination set can attack only one of 12 disjoint all-key
    # committees. If even one change is allowed between batches the horizon
    # bound must have a different premise.
    votes={i:i//6 for i in range(375)}
    groups=[list(range(6*i,6*i+6)) for i in range(12)]
    op=Guard(votes,1000,mode='support',quorum=6)
    for committee in groups:
        check(op.offer(ranked(committee),copies=64)['accept'])
    cert=op.certificate()
    rotating=sum(64 for subset in groups if len(set(subset))<=10)
    check(cert['upper']==64 and cert['exact'] and rotating==768)
    return dict(fixed_source=64,rotating_per_batch=rotating,epochs=len(groups),
                each=64,accepted=op.accepted)


def aliases():
    votes={i:(i//13,4) for i in range(375)}
    keys={f'copy-{j}':j%2 for j in range(22)}
    opts=dict(budget=38,quorum=7,aliases=keys,version='demo1')
    op=Guard(votes,**opts)
    check(op.offer(ranked(list(keys)))['reason']=='short')
    check(op.offer(ranked([0,1,2,3,4,5,13]))['reason']=='disagree')
    check(op.offer(ranked(range(7)),copies=38,commit=False)['accept'] and op.accepted==0)
    check(op.offer(ranked(range(7)),copies=38)['accept'])
    save=json.loads(json.dumps(op.export()))
    check(not op.offer(ranked(range(7)))['accept'] and save==op.export())
    restored=Guard(votes,**opts).restore(save)
    check(restored.export()==save and restored.certificate()==op.certificate())
    different=votes.copy()
    different[374]=(99,4)
    bad=[lambda: Guard(votes,38,errors=376),
         lambda: Guard(votes,38,quorum=0),
         lambda: Guard(votes,38,mode='unclear'),
         lambda: Guard(votes,38,aliases={1:1}),
         lambda: op.offer([(0,1),(1,2)]),
         lambda: op.offer([(400,1)]),
         lambda: op.offer([(False,1)]),
         lambda: op.offer(ranked(range(7)),copies=0),
         lambda: op.restore(save),
         lambda: Guard(different,**opts).restore(save),
         lambda: Guard(votes,**opts).restore(dict(save,accepted=0))]
    for trial in bad:
        try:
            trial()
        except ValueError:
            continue
        raise ArithmeticError('invalid data accepted')
    return dict(duplicate_votes='collapsed',different_identity='rejected',bad_rejected=len(bad),
                replay='identical',refusal_drift=0)


def contrast():
    # Same emissions and true source values, two unobservable completions
    # of new target meanings, and all 375 sources are correct.
    base=[1]*768
    offer=[0]*768
    nets=[sum(int(x==truth)-int(y==truth) for x,y in zip(offer,base)) for truth in (0,1)]
    check(nets==[768,-768])
    return dict(source_errors=0,possible_changes=nets)


def semantics():
    tests=0
    for size in range(1,13):
        for truth in product((0,1),repeat=size):
            misses=truth.count(1)
            # All ballots initially propose 0. In the completion, only 0
            # votes are honest. A tied majority abstains.
            check((0 not in truth)==(misses>=size))
            check((truth.count(0)*2<=size)==(misses>=(size+1)//2))
            check((not all(t==0 for t in truth))==(misses>=1))
            tests+=1
    votes={k:k//4 for k in range(12)}
    guard=Guard(votes,100,errors=3,mode='majority',quorum=1,
                quorum_by_label={1:2,2:4})
    history=[]
    for label in (0,1,2):
        keys=list(range(4*label,4*label+4))
        for j in range(4):
            row=keys[j:]+keys[:j]
            result=guard.offer(ranked(row),copies=j+1)
            check(result['accept'] and len(result['selected'])==2**label)
            history.append((result['selected'],j+1))
    opt=max(sum(w for committee,w in history
                if len(set(committee).intersection(err))*2>=len(committee))
             for err in combinations(range(12),3))
    check(guard.upper==opt and guard.certificate()['exact'])
    return dict(voter_truth_tables=tests,heterogeneous_exact=opt)


def runtime():
    cases=[]
    for func in (classes,finite_field):
        tic=process_time_ns()
        result=func()
        t=process_time_ns()-tic
        cases.append(dict(function=func.__name__,cpu_ns=t,rows=result['first']['total']))
    return cases


if __name__=='__main__':
    if sys.argv[1:]==['time']:
        out=runtime()
    else:
        out=dict(synthetic_only=True,checked=small(),aliases=aliases(),drift=changes(),
                 fixed_49=classes(),fixed_1=finite_field(),unidentified=contrast(),
                 definitions=semantics())
    print(json.dumps(out,sort_keys=True,indent=2))
