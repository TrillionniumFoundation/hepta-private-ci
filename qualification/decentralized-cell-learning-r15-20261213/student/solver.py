"""Positive STRIPS in four untyped domains. The planner only receives fitted operators."""
import collections
import hashlib
import itertools
import random
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from panel import clean

def parse(path):
    stack=[[]]
    for w in re.findall(r'\(|\)|[^\s()]+', clean(path)):
        if w == '(':
            stack.append([])
        elif w == ')':
            t=tuple(stack.pop())
            stack[-1].append(t)
        else:
            stack[-1].append(w)
    ((expr,),)=stack
    assert expr[0]=='define'
    return expr[2:]

def terms(t):
    return frozenset(t[1:] if t[0]=='and' else [t])

def problem(path):
    d={x[0]:x[1:] for x in parse(path)}
    if d[':objects'][-2:]==('-', 'block'):
        d[':objects']=d[':objects'][:-2]
    assert '-' not in d[':objects']
    return tuple(sorted(d[':objects'])),frozenset(d[':init']),terms(d[':goal'][0])

@dataclass(frozen=True,order=True)
class Rule:
    n:int
    pre:frozenset
    add:frozenset
    delete:frozenset
    forbid:frozenset=frozenset()

def substitute(terms, values):
    return frozenset((f[0],*(values[k] for k in f[1:])) for f in terms)

def domain(path):
    result={}
    for row in parse(path):
        if row[0]!=':action':
            continue
        d=dict(zip(row[2::2],row[3::2],strict=True))
        v={key:i for i,key in enumerate(d[':parameters'])}
        pre=terms(d[':precondition'])
        effects=terms(d[':effect'])
        assert all(x[0]!='not' for x in pre)
        add=[x for x in effects if x[0]!='not']
        delete=[x[1] for x in effects if x[0]=='not']
        result[row[1]]=Rule(len(v),substitute(pre,v),substitute(add,v),substitute(delete,v))
    return result

def bind(r,args):
    return Rule(r.n, *(substitute(g,args) for g in (r.pre,r.add,r.delete,r.forbid)))

def applicable(r,s):
    return r.pre<=s and r.forbid.isdisjoint(s)

def env_step(r,s):
    if not applicable(r,s):
        raise ValueError('illegal call')
    return (s-r.delete)|r.add

def ground(model,objects,start):
    # Eliminate invariant constraints before grounding all combinations.
    dynamic={v[0] for r in model.values() for v in r.add | r.delete}
    for a,r in sorted(model.items()):
        masks=[set(objects) for _ in range(r.n)]
        for f in r.pre:
            if f[0] not in dynamic:
                rows=[t for t in start if t[0]==f[0]]
                for j,i in enumerate(f[1:],1):
                    masks[i].intersection_update(t[j] for t in rows)
        for args in itertools.product(*(sorted(x) for x in masks)):
            if len(set(args))!=len(args):
                continue
            g=bind(r,args)
            if all(x[0] in dynamic or x in start for x in g.pre):
                yield (a,args),g

def walk(name,index,task,env,n=64):
    rng=random.Random('r15/'+name+'/'+str(index))
    objects,start,_=task
    pool=list(ground(env,objects,start))
    s=start
    for i in range(n):
        def possible():
            return [(k,env_step(r,s)) for k,r in pool if applicable(r,s) and env_step(r,s)!=s]
        choices=possible()
        if not choices:
            s=start
            choices=possible()
        k,t=rng.choice(choices)
        yield k,s,t
        s=t

def lift(s,args):
    # Distinct bindings give unique variable indices.
    v={key:i for i,key in enumerate(args)}
    assert len(v)==len(args)
    return substitute((x for x in s if all(y in v for y in x[1:])),v)

@dataclass
class Evidence:
    n:int
    count:int
    before:collections.Counter
    up:collections.Counter
    down:collections.Counter

def collect(trace):
    rows={}
    for (op,args),s,t in trace:
        e=rows.setdefault(op,Evidence(len(args),0,*[collections.Counter() for _ in range(3)]))
        assert e.n==len(args)
        e.count+=1
        assert len(lift(s^t,args))==len(s^t)
        for x,y in zip([e.before,e.up,e.down],[s,t-s,s-t]):
            x.update(lift(y,args))
    return rows

def merge(packets):
    total={}
    for packet in packets:
        for op,e in packet.items():
            x=total.setdefault(op,Evidence(e.n,0,*[collections.Counter() for _ in range(3)]))
            assert x.n==e.n and e.count>0
            x.count+=e.count
            x.before.update(e.before)
            x.up.update(e.up)
            x.down.update(e.down)
    return total

def fit(rows):
    model={}
    for a,e in rows.items():
        assert e.up.keys().isdisjoint(e.down)
        assert all(e.before[f]+n<=e.count for f,n in e.up.items())
        assert all(e.before[f]>=n for f,n in e.down.items())
        pre=frozenset(f for f,k in e.before.items() if k==e.count)
        model[a]=Rule(e.n,pre,frozenset(e.up),frozenset(e.down))
    return model

def canon(model):
    return [(a,r.n,*[sorted(s) for s in (r.pre,r.add,r.delete,r.forbid)]) for a,r in sorted(model.items())]

def fingerprint(model):
    return hashlib.sha256(repr(canon(model)).encode()).hexdigest()

def compile_solver(folder):
    binary=Path(folder).resolve()/'search'
    subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Werror','-O3',
                    str(Path(__file__).with_name('search.cpp')),'-o',str(binary)],check=True)
    return str(binary)

def plan(binary,model,task,cap=2048):
    objects,start,goal=task
    pool=list(ground(model,objects,start))
    keys={}
    def encode(t):
        return ' '.join([str(len(t)),*(str(keys.setdefault(x,len(keys))) for x in sorted(t))])
    preamble=[encode(start),encode(goal)]
    payload=[' '.join(encode(z) for z in [g.pre,g.add,g.delete,g.forbid]) for _,g in pool]
    data='\n'.join([f'{len(keys)} {len(pool)} {cap}',*preamble,*payload])+'\n'
    # Search runs in a separate program receiving only the fitted task.
    out=subprocess.check_output([binary],input=data,text=True)
    expanded,ok,*ids=map(int,out.split())
    assert 0<=expanded<=cap and all(0<=i<len(pool) for i in ids)
    return expanded,([pool[i][0] for i in ids] if ok else None)

def execute(env,task,actions):
    objects,state,goal=task
    if actions is None:
        return 'unsolved',0
    for i,(op,args) in enumerate(actions):
        if i==256:
            return 'truncated',i
        if op not in env or len(args)!=env[op].n or not set(args)<=set(objects):
            return 'malformed',i+1
        try:
            state=env_step(bind(env[op],args),state)
        except ValueError:
            return 'illegal',i+1
    return ('success' if goal<=state else 'miss'),len(actions)
