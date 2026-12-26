"""Compile before decoding. At execution, the native operator determines each state update."""
from collections import defaultdict,Counter
import csv
import hashlib
import json
from pathlib import Path
import random
import sys
import tempfile
import numpy as np

from build import HERE,sha,compiler,COMMIT
sys.path[:0]=[str(HERE.parent/'student'),str(HERE.parent/'compose')]
from solver import problem,ground,bind,env_step,fit,fingerprint,substitute
from compose import source,match
from forest import build as forest_schedule
from panel import DOMAINS,PIN

Q=1<<24

def head(atoms,r):
    # First row marks any missed precondition. Rows 1..k are the new bits.
    # Sixteen action logits, one value and one risk row.
    assert len(atoms)<=15 and not r.forbid
    w=np.zeros((18,22),dtype=np.int64)
    b=np.zeros(18,dtype=np.int64)
    b[0]=Q*(2*len(r.pre)-1)//4
    for i,t in enumerate(atoms):
        w[0,i]=-Q//2 if t in r.pre else 0
        b[i+1]=Q//4 if t in r.add else -Q//4
        w[i+1,i]=0 if t in r.add|r.delete else Q//2
    assert max(abs(w).sum(1)+abs(b))<=8*Q
    raw=w.astype('>i8').tobytes()+b.astype('>i8').tobytes()
    assert len(raw)==3312
    return raw

def affine(raw,n):
    w=np.frombuffer(raw,dtype='>i8').astype('i8')
    mat=w[:396].reshape(18,22)
    b=w[396:]
    x=np.arange(1<<n,dtype='i8')[:,None]>>np.arange(22)&1
    y=x@mat.T+b
    out=((y[:,1:1+n]>0) << np.arange(n)).sum(axis=1)
    out[y[:,0]>0]=65535
    return out

def decode_task(model,task):
    objects,state,goal=task
    if match(model):
        names,(pop,release,pick,link)=match(model)
        def graph(s):
            return {x[1]:x[2] for x in s if x[0]==names['E']}
        result=[]
        for x,a,b in forest_schedule(objects,graph(state),graph(goal)):
            result.extend([(pick,(x,)) if a is None else (pop,(x,a)),
                          (release,(x,)) if b is None else (link,(x,b))])
        return result
    # Treat predicates an operator both consumes and replaces as position variables.
    # Solve the other prerequisites before moving the shared resource.
    transient=set()
    for r in model.values():
        transient|={x[0] for x in r.delete}&{x[0] for x in r.add}
    producers=defaultdict(list)
    for code,r in ground(model,objects,state):
        for v in r.add:
            producers[v].append((code,r))
    plan=[]
    def reach(t,trail):
        nonlocal state
        if t in state:
            return
        if t in trail:
            raise ValueError('cyclic unachieved prerequisite')
        def cost(pair):
            code,r=pair
            todo=r.pre-state
            return sum(z[0] not in transient for z in todo),len(todo),code
        code,r=min(producers[t],key=cost)
        for p in sorted(r.pre,key=lambda z:(z[0] in transient,z)):
            reach(p,trail|{t})
        state=env_step(r,state)
        plan.append(code)
    for item in sorted(goal):
        reach(item,set())
    assert goal<=state
    return plan

def validate(model,prefix,registry,tmp,compile_op,index):
    funcs={}
    rng=random.Random(153)
    for op,r in sorted(model.items()):
        name=prefix+'/'+op
        spec=registry[name]
        atoms=sorted(r.pre|r.add|r.delete)
        assert atoms==[tuple(t) for t in spec['slots']]
        program=('\n'.join(spec['source'])+'\n').encode()
        native,digest=compile_op(tmp/f'kernel{len(index)}.so',program)
        raw=head(atoms,r)
        table=affine(raw,len(atoms))
        for i in range(len(table)):
            state=frozenset(x for j,x in enumerate(atoms) if i>>j&1)
            expected=65535
            if r.pre<=state:
                dst=env_step(r,state)
                expected=sum(1<<j for j,x in enumerate(atoms) if x in dst)
            assert expected==table[i]==native(i)
        for i in [len(table),2**32-1]+[rng.randrange(len(table),2**32) for _ in range(512)]:
            assert native(i)==65535
        funcs[op]=(atoms,native,table)
        index[name]=dict(input=sha(program),native=digest,q24=sha(raw),
                         words=len(table),outside=514,slots=len(atoms))
    return funcs

def run(planning,hepta,out):
    spec=json.loads((HERE.parent/'compose/operators.json').read_bytes())
    index={}
    rows=[]
    calls=Counter()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        compile_op=compiler(hepta,tmp)
        for d in DOMAINS:
            files,env,model,logs=source(planning,d)
            info=validate(model,d,spec,tmp,compile_op,index)
            for tag,p in files[8:]:
                task=problem(p)
                seq=decode_task(model,task)
                obj,state,goals=task
                original=state
                for op,args in seq:
                    atoms,fn,table=info[op]
                    concrete=[(t[0],*(args[j] for j in t[1:])) for t in atoms]
                    mask=sum(1<<j for j,v in enumerate(concrete) if v in state)
                    y=fn(mask)
                    assert y!=65535 and y==table[mask]
                    state=(state-frozenset(concrete))|frozenset(x for j,x in enumerate(concrete) if y>>j&1)
                    # The oracle is checked after dispatch. It never proposes the next action.
                    original=env_step(bind(env[op],args),original)
                    assert state==original
                    calls[d+'/'+op]+=1
                assert goals<=state
                rows.append([d,p.name,tag<=32,len(obj),len(seq),int(len(seq)<=256),
                             sha(repr(seq).encode()),sha(repr(sorted(state)).encode())])
            print(d,len(files)-8,sum(x[4] for x in rows if x[0]==d),flush=True)
    assert set(index)==set(spec)
    out.mkdir(exist_ok=True,parents=True)
    with (out/'paths.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('domain,file,registered,objects,calls,within256,plan_sha256,state_sha256'.split(','))
        w.writerows(rows)
    data=dict(compiler=COMMIT,problems=PIN,operators=index,calls=calls,total_calls=sum(calls.values()),
              count=len(rows),within256=sum(x[5] for x in rows),registered=sum(x[2] for x in rows),
              registered_within256=sum(x[5] for x in rows if x[2]),native_hia=True,native_rust=False)
    (out/'results.json').write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
    print(data['count'],data['within256'],data['registered_within256'],data['total_calls'])

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    run(sys.argv[1],sys.argv[2],Path(sys.argv[3]) if len(sys.argv)>3 else HERE)
