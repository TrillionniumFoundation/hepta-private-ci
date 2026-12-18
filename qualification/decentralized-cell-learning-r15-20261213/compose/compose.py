"""Post-registered experiment. Recognize an invertible chain fragment up to symbol renaming."""
import csv
import hashlib
import itertools
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'student'))
sys.path.insert(0,str(HERE.parents[1]/'decentralized-cell-learning-r13-20261212'/'proposal'))
from reference import interpret
from panel import cases
from solver import (Rule,bind,collect,fit,merge,problem,walk,domain,execute,env_step,
                    fingerprint)

def template(labels):
    def rule(n,p,a,d):
        def lit(s):
            return frozenset((labels[t[0]], *map(int,t[1:])) for t in s.split())
        return Rule(n,lit(p),lit(a),lit(d))
    return (rule(2,'E01 C0 F','H0 C1','E01 C0 F'),
            rule(1,'H0','F C0 T0','H0'),
            rule(1,'C0 T0 F','H0','C0 T0 F'),
            rule(2,'H0 C1','E01 C0 F','H0 C1'))

def match(model):
    # Match the four learned operators by structure, never by English name.
    symbols=defaultdict(set)
    for r in model.values():
        for t in r.pre|r.add|r.delete:
            symbols[len(t)-1].add(t[0])
    inv={v:k for k,v in sorted(model.items())}
    for e in sorted(symbols[2]):
        for f in sorted(symbols[0]):
            for c,h,t in itertools.permutations(sorted(symbols[1]),3):
                labels=dict(E=e,F=f,C=c,H=h,T=t)
                shape=template(labels)
                if all(r in inv for r in shape):
                    return labels,tuple(inv[x] for x in shape)
    return None

def chain_plan(model,task,fast=True):
    obj,start,goal=task
    found=match(model)
    if not found:
        return None,0
    w,(pop,release,pick,link)=found
    E=w['E']
    def graph(facts):
        edges=[(x[1],x[2]) for x in facts if x[0]==E]
        assert len(edges)==len(dict(edges))==len(set(y for _,y in edges))
        return dict(edges)
    current=graph(start)
    required=graph(goal)
    if len(required)!=len(goal):
        return None,0
    bottom=set(obj)-required.keys()
    if len(bottom)!=1 or len(set(required.values()))!=len(obj)-1:
        return None,0
    root,=bottom
    above={y:x for x,y in required.items()}
    order=[root]
    while order[-1] in above and len(order)<len(obj):
        order.append(above[order[-1]])
    if set(order)!=set(obj):
        return None,0
    ready=set()
    for x in order:
        if current.get(x)!=required.get(x):
            break
        ready.add(x)
    state=start
    calls=[]
    def step(op,*args):
        nonlocal state
        state=env_step(bind(model[op],args),state)
        calls.append((op,args))
    rounds=0
    while len(ready)<len(order):
        rounds+=1
        if rounds>2*len(obj):
            return None,rounds
        on=graph(state)
        free=set(obj)-set(on.values())
        want=order[len(ready)]
        anchor=required.get(want)
        if (fast or len(on)==max(0,len(ready)-1)) and want in free and (not anchor or anchor in free):
            if want in on:
                step(pop,want,on[want])
            else:
                step(pick,want)
            if anchor is None:
                step(release,want)
            else:
                step(link,want,anchor)
            ready.add(want)
        else:
            # First release obstructions above the required object or its support.
            child={y:x for x,y in on.items()}
            movable=sorted((free & on.keys())-ready)
            if not movable:
                return None,rounds
            move=movable[0]
            for target in [want,anchor]:
                if fast and target in child:
                    move=target
                    seen=set()
                    while move in child:
                        if move in seen:
                            return None,rounds
                        seen.add(move)
                        move=child[move]
                    break
            step(pop,move,on[move])
            step(release,move)
    assert goal<=state
    return calls,rounds

def hia(rule,layout=None):
    # Bit positions are local to each operator. Outside the layout fail with 65535.
    required=rule.pre|rule.add|rule.delete
    atoms=sorted(required) if layout is None else list(layout)
    if len(set(atoms))!=len(atoms) or not required.issubset(atoms):
        raise ValueError("layout omits a tested or updated fact")
    assert len(atoms)<=15 and not rule.forbid
    full=(1<<len(atoms))-1
    key=lambda group:sum(1<<i for i,x in enumerate(atoms) if x in group)
    p,a,d=map(key,(rule.pre,rule.add,rule.delete))
    lines=['hia-asm.v1 hepta.hia.program.v6 learned_op','exports(propose)',
           'fn propose(x:u32) -> (u32) effects() entry(entry)','block entry(x:u32)']
    def emit(text,kind='u32'):
        name='v'+str(len(lines)-4)
        lines.append(f'  {name}:{kind} = {text}')
        return name
    def const(x):
        return emit('const() '+json.dumps({'value':x},separators=(',',':')))
    need=const(p)
    ok=emit(f'compare.eq({emit(f"bit.and(x,{need})")},{need})','bool')
    erased=emit(f'bit.and(x,{const(full^d)})')
    result=emit(f'bit.or({erased},{const(a)})')
    error=const(65535)
    chosen=emit(f'select({ok},{result},{error})')
    narrow=emit(f'compare.le(x,{const(full)})','bool')
    out=emit(f'select({narrow},{chosen},{error})')
    lines.extend([f'  ret({out})','end'])
    inputs=np.array([*range(full+1),full+1,2**32-1],dtype='u4')
    result=interpret(lines,inputs)
    for value,y in zip(inputs.tolist(),result.tolist()):
        state=frozenset(x for i,x in enumerate(atoms) if value>>i&1)
        expected=key(env_step(rule,state)) if value<=full and rule.pre<=state else 65535
        assert y==expected
    return atoms,lines,len(inputs)

def source(base,name):
    files=cases(base,name)
    env=domain(files[0][1].parent/'domain.pddl')
    logs=[list(walk(name,i,problem(p),env)) for i,(_,p) in enumerate(files[:4])]
    model=fit(merge([collect(t[:16]) for t in logs]))
    return files,env,model,logs

def evaluate(base,dest):
    rows=[]
    programs={}
    for d in ['blocks','ferry','gripper','miconic']:
        files,env,m,logs=source(base,d)
        for op,r in m.items():
            slots,code,n=hia(r)
            programs[d+'/'+op]=dict(slots=slots,source=code,checked=n)
        assert bool(match(m))==(d=='blocks')
        if d!='blocks':
            continue
        # An arbitrary relabeling of all predicate and action names must behave identically.
        vocab=sorted({t[0] for r in m.values() for t in r.pre|r.add|r.delete})
        rename={k:'p'+str(len(vocab)-i) for i,k in enumerate(vocab)}
        ops={k:'f'+str(37-i) for i,k in enumerate(sorted(m))}
        def rel(s):
            return frozenset((rename[x[0]],*x[1:]) for x in s)
        renamed={ops[k]:Rule(r.n,rel(r.pre),rel(r.add),rel(r.delete)) for k,r in m.items()}
        assert all(not match({a:r for a,r in m.items() if a!=b}) for b in m)
        for n,p in files[8:]:
            task=problem(p)
            obj,s,g=task
            for fast in [False,True]:
                seq,steps=chain_plan(m,task,fast)
                alt,t=chain_plan(renamed,(obj,rel(s),rel(g)),fast)
                if seq is not None:
                    assert t==steps and alt==[(ops[k],a) for k,a in seq]
                status,calls=execute(env,task,seq)
                assert seq is None or len(seq)<=4*len(obj)-2
                rows.append([p.name,len(obj),'primary' if n<=32 else ('correction' if len(obj)<=32 else 'large'),
                             'direct' if fast else 'reset',steps,len(seq) if seq is not None else -1,
                             calls,status,hashlib.sha256(repr(seq).encode()).hexdigest()])
    with (dest/'long.csv').open('w') as file:
        w=csv.writer(file,lineterminator='\n')
        w.writerow('file,n,split,arm,rounds,planned,calls,status,plan_sha256'.split(','))
        w.writerows(rows)
    (dest/'operators.json').write_text(json.dumps(programs,sort_keys=True,indent=2)+'\n')
    print('HIA',len(programs),sum(x['checked'] for x in programs.values()))
    print(Counter((x[2],x[3],x[7]) for x in rows))

if __name__=='__main__':
    evaluate(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
