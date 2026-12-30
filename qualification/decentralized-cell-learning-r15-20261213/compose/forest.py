"""Independent lower bound and constructive circuit for a fully specified support forest."""
from collections import Counter, deque
import csv
import hashlib
import json
import sys
from pathlib import Path

from compose import HERE,source,match,problem,chain_plan,bind,env_step

def path(x,m):
    seen=set()
    while x in m:
        x=m[x]
        if x in seen:
            raise ValueError('not a forest')
        seen.add(x)
    return seen

def bound(obj,f,g):
    # Stable prefix, read from the two forests only.
    assert len(set(f.values()))==len(f) and len(set(g.values()))==len(g)
    stable=set()
    repeat=set()
    for x in obj:
        a=path(x,f)
        b=path(x,g)
        if all(f.get(z)==g.get(z) for z in a|{x}):
            stable.add(x)
        elif a&b:
            repeat.add(x)
    return stable,repeat,2*(len(obj)-len(stable)+len(repeat))

def build(obj,f,g):
    """A scheduling heuristic for forests. Optimal under one target column."""
    s=dict(f)
    done,_,_=bound(obj,f,g)
    todo=set(obj)-done
    moves=[]
    while todo:
        assert len(moves)<2*len(obj)
        clear=set(obj)-set(s.values())
        direct=[x for x in sorted(todo&clear) if x not in g or g[x] in done&clear]
        if direct:
            x=direct[0]
            y=g.get(x)
            todo.remove(x)
            done.add(x)
        else:
            # Acyclic goal forest always has a frontier.
            frontier=[x for x in sorted(todo) if x not in g or g[x] in done]
            assert frontier
            above={b:a for a,b in s.items()}
            x=next(t for t in [frontier[0],g.get(frontier[0])] if t in above)
            while x in above:
                x=above[x]
            assert x in s and x in todo
            y=None
        moves.append((x,s.pop(x,None),y))
        if y is not None:
            s[x]=y
    assert s==g
    return moves

def bfs(n):
    # Exact distance with either an empty hand or one held object. No macro edges.
    obj=tuple(range(n))
    target=tuple([-1,*range(n-1)])
    q=deque([target])
    distances={target:0}
    count=0
    while q:
        state=q.popleft()
        d=distances[state]
        clear=sorted(set(obj)-set(state))
        if -2 not in state:
            f={i:b for i,b in enumerate(state) if b!=-1}
            g={i:i-1 for i in obj if i}
            assert bound(obj,f,g)[2]==2*len(build(obj,f,g))==d
            count+=1
            choices=[(x,-2) for x in clear]
        else:
            x=state.index(-2)
            choices=[(x,y) for y in [-1,*clear] if y!=x]
        for x,y in choices:
            t=state[:x]+(y,)+state[x+1:]
            if t not in distances:
                distances[t]=d+1
                q.append(t)
    return dict(n=n,states=len(distances),empty=count,max_distance=max(distances.values()))

def main(root,dest):
    files,env,model,_=source(root,'blocks')
    names,(pop,release,pick,link)=match(model)
    entries=[]
    for n,p in files[8:]:
        obj,s,goal=task=problem(p)
        f={t[1]:t[2] for t in s if t[0]==names['E']}
        g={t[1]:t[2] for t in goal if t[0]==names['E']}
        assert (names['F'],) in s
        assert {x[1] for x in s if x[0]==names['T']}==set(obj)-set(f)
        assert {x[1] for x in s if x[0]==names['C']}==set(obj)-set(f.values())
        assert set(g)|set(g.values())<=set(obj)
        if len(g)+1!=len(obj):
            assert goal==frozenset([(names['F'],),*((names['E'],x,y) for x,y in g.items()),
                                     *((names['T'],x) for x in set(obj)-set(g))])
        stable,repeat,lb=bound(obj,f,g)
        moves=build(obj,f,g)
        actions=[]
        for x,old,new in moves:
            actions.append((pick,(x,)) if old is None else (pop,(x,old)))
            actions.append((release,(x,)) if new is None else (link,(x,new)))
        for k,a in actions:
            s=env_step(bind(env[k],a),s)
        assert goal<=s and lb<=len(actions)<=4*len(obj)
        if len(g)==len(obj)-1:
            seq,_=chain_plan(model,task,True)
            assert actions==seq and lb==len(actions)
        cls='solved' if len(actions)<=256 else ('infeasible' if lb>256 else 'unknown')
        entries.append([p.name,len(obj),len(obj)-len(g),'primary' if n<=32 else
                        'correction' if len(obj)<=32 else 'large',len(stable),len(repeat),
                        lb,len(actions),cls,hashlib.sha256(repr(actions).encode()).hexdigest()])
    with (dest/'forest.csv').open('w') as file:
        w=csv.writer(file,lineterminator='\n')
        w.writerow('file,n,roots,split,stable,forced_extra,lower,executed_uncapped,under256,plan_sha256'.split(','))
        w.writerows(entries)
    counts=Counter(x[8] for x in entries)
    exact=[bfs(n) for n in range(1,8)]
    print(counts,exact[-1])
    (dest/'exact.json').write_text(json.dumps(dict(sizes=exact,status=counts),indent=2,sort_keys=True)+'\n')

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
