"""Trace regret through positive-probability histories, including Q24 ties."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from model import build,canonical,sha,S,B,ROOT
from proof import occupancy,number


def values(nodes,g,eta,allow):
    # Real-valued Fraction expressions, with the threshold constant outside the tree.
    actions=[]
    sets=[None]*len(nodes)
    best=[None]*len(nodes)
    policy=[None]*len(nodes)
    cost=F(1,100)
    e=F(eta,g)
    for i in reversed(range(len(nodes))):
        tick,c,p,moves=nodes[i]
        base=F(-c,g)
        def terminal(a):
            u=base+a
            return u-5*max(0,-u-e)-cost
        fail,success=terminal(-1),terminal(1)
        table={a:fail+F(y,g)*(success-fail) for a,y in ((5,p),(4,g-p))}
        if allow:
            table[0]=terminal(0)
        for a,d,edges in moves:
            table[a]=sum(F(w,d)*best[j] for w,j in edges)-cost
        best[i]=max(table.values())
        sets[i]=tuple(a for a in sorted(table) if table[a]==best[i])
        policy[i]=sets[i][0]
        actions.append(table)
    actions.reverse()
    return actions,sets,policy


def flow(nodes,roots,plan):
    mass={root:F(1,len(roots)) for root in roots}
    for i,(_,_,_,moves) in enumerate(nodes):
        if i not in mass:
            continue
        if plan[i] in (1,2,3):
            (_,d,edges),=[z for z in moves if z[0]==plan[i]]
            for w,j in edges:
                if w:
                    assert j not in mass
                    mass[j]=F(w,d)*mass[i]
    return mass


def least(nodes,roots,old,maximizers,guard=None):
    """Minimum number of deterministic history labels to change for raw optimality."""
    inf=len(nodes)+1
    price=[0]*len(nodes)
    selected=[None]*len(nodes)
    for i in reversed(range(len(nodes))):
        best=(inf,6)
        for a in maximizers[i]:
            if guard is not None and a not in guard[i]:
                continue
            cost=int(a!=old[i])
            for act,_,edges in nodes[i][3]:
                if a==act:
                    cost+=sum(price[j] for w,j in edges if w)
            best=min(best,(cost,a))
        price[i],selected[i]=best
    need=sum(price[j] for j in roots)
    if need>=inf:
        return None,None
    new=list(old)
    for i in flow(nodes,roots,selected):
        new[i]=selected[i]
    assert sum(a!=b for a,b in zip(old,new))==need
    return need,new


def trail(nodes,roots,target):
    if target in roots:
        return roots.index(target),[]
    parents={}
    for i,(_,_,_,moves) in enumerate(nodes):
        for a,d,kids in moves:
            for outcome,(w,j) in enumerate(kids):
                parents[j]=(i,a,-2 if len(kids)==1 else outcome-1)
    path=[]
    while target not in roots:
        target,a,event=parents[target]
        path.append((a,event))
    return roots.index(target),path[::-1]


def paths(nodes,g,i,labels,first):
    leaves=[]
    def walk(k,arm,row):
        a=arm
        tick,c,p,moves=nodes[k]
        if a in (0,4,5):
            leaves.append(dict(action=a,calls=tick+1,suffix=row,fee=str(F(c,g)),posterior=str(F(p,g))))
            return
        (_,d,kids),=[z for z in moves if z[0]==a]
        for outcome,(w,j) in enumerate(kids):
            if w:
                walk(j,labels[j],row+[(a,-2 if len(kids)==1 else outcome-1)])
    walk(i,first,[])
    return leaves


def check(nodes,roots,g,plan,eta,answer):
    roll=occupancy(nodes,roots,g,plan,range(len(roots)))
    assert roll['lower']<=eta<=roll['upper']
    assert number(roll['J'])==answer
    return roll['J']


def arm(r,q,roots,record):
    allow=record['allow']
    eta=F(record['grid']['threshold']['ratio'])*S
    raw=F(record['raw_optimal']['threshold']['ratio'])*B
    assert eta.denominator==raw.denominator==1
    eta,raw=int(eta),int(raw)
    _,qset,old=values(q,S,eta,allow)
    scores,optset,optimal=values(r,B,raw,allow)
    assert sha(bytes(old))==record['grid_policy']['policy_sha256']
    assert sha(bytes(optimal))==record['raw_policy']['policy_sha256']
    mass=flow(r,roots,old)
    qvalue=check(q,roots,S,old,eta,record['grid']['best'])
    before=check(r,roots,B,old,raw,record['raw_replay']['mixture']['J'])
    after=check(r,roots,B,optimal,raw,record['raw_optimal']['best'])
    total=F(0)
    details=[]
    for i,w in mass.items():
        local=scores[i][optimal[i]]-scores[i][old[i]]
        if not local:
            continue
        total+=local*w
        world,prefix=trail(r,roots,i)
        details.append(dict(index=i,world=world,prefix=prefix,tick=r[i][0],
            q_optimizers=qset[i],raw_optimizers=optset[i],q_chosen=old[i],
            raw_chosen=optimal[i],weight=number(w),local_gap=number(local),
            contribution=number(local*w),old_leaves=paths(r,B,i,old,old[i]),
            new_leaves=paths(r,B,i,optimal,optimal[i])))
    assert total==after-before and number(total)==record['regret']
    min_changes,_=least(r,roots,old,optset)
    guarded,both=least(r,roots,old,optset,qset)
    assert min_changes is not None
    if guarded is not None:
        assert min_changes<=guarded
        assert check(q,roots,S,both,eta,record['grid']['best'])==qvalue
        assert check(r,roots,B,both,raw,record['raw_optimal']['best'])==after
    return dict(allow=allow,positive_states=len(mass),
                changed_on_old=sum(old[i]!=optimal[i] for i in mass),
                changed_all=sum(a!=b for a,b in zip(old,optimal)),
                raw_optimal_minimum=min_changes,retaining_grid_optimality=guarded,
                both_plan=sha(bytes(both)) if both else None,
                strict_advantage=details,loss=number(total))


def run(repo,record):
    cfg,q,r,roots,_=build(repo)
    return dict(design=cfg['panels'],witnesses=[arm(r,q,roots,z) for z in record['arms']])


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--out',type=Path)
    p.add_argument('--compare',type=Path)
    opts=p.parse_args()
    import json
    result=run(opts.repo,json.loads((ROOT/'answer.json').read_bytes()))
    b=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    if opts.out:
        with opts.out.open('xb') as f:
            f.write(b)
    if opts.compare:
        assert opts.compare.read_bytes()==b
    print(sha(b),len(b),b.decode())
