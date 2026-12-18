"""Recover key positions and transient interfaces from conservation, without a rule-template match."""
from pathlib import Path
import itertools,sys,hashlib,json,csv,random
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'compose'),str(HERE.parent/'student')]
from forest import build
from compose import source,problem,Rule,env_step,bind

def discover(model):
    arity={}
    for r in model.values():
        for fact in r.add|r.delete|r.pre:
            assert arity.setdefault(fact[0],len(fact)-1)==len(fact)-1
    def candidates(n):return sorted(v for v,a in arity.items() if a==n)
    for free,held in itertools.product(candidates(0),candidates(1)):
        slot=[v for v in candidates(1)+candidates(2) if v!=held]
        for idx in itertools.product(*(range(arity[v]+1) for v in slot)):
            key={v:i for v,i in zip(slot,idx) if i}
            if sorted(arity[v] for v in key)!=[1,2]:continue
            actions={}
            for name,r in sorted(model.items()):
                if r.forbid or not r.delete<=r.pre:break
                opening=(free,) in r.delete
                if opening==((free,) in r.add):break
                before,after=(r.delete,r.add) if opening else (r.add,r.delete)
                lock=[a for a in after if a[0]==held]
                pos=[a for a in before if a[0] in key]
                if len(lock)!=1 or len(pos)!=1:break
                if any(a[0] in key for a in after) or any(a[0]==held for a in before):break
                rec=pos[0]
                if rec[key[rec[0]]]!=lock[0][1] or sorted(rec[1:])!=list(range(r.n)):break
                tag=opening,len(rec)-1
                if tag in actions:break
                actions[tag]=(name,rec,key[rec[0]])
            else:
                if len(actions)==2*len(key):
                    yield free,held,key,actions

def structure(obj,facts,keys):
    f={}
    seen=set()
    for atom in facts:
        if atom[0] not in keys:continue
        j=keys[atom[0]]
        x=atom[j]
        assert x in obj and x not in seen
        seen.add(x)
        if len(atom)==3:f[x]=atom[3-j]
    assert set(f.values())<=set(obj) and len(f)==len(set(f.values()))
    return f,seen

def release(obj,f,g):
    # Release all binary records before building requested ones.
    for rel,rev in [(f,False),(g,True)]:
        h=dict(rel)
        buf=[]
        while h:
            top=min(set(h)-set(h.values()))
            buf.append((top,h.pop(top)))
        if not rev:
            for x,y in buf:yield x,y,None
        else:
            for x,y in reversed(buf):yield x,None,y

def solve(spec,task,method):
    free,held,key,actions=spec
    obj,s,g=task
    assert (free,) in s and not any(t[0]==held for t in s)
    old,p=structure(obj,s,key)
    new,q=structure(obj,g,key)
    assert set(obj)==p
    assert set(obj)==q or (len(new)==len(obj)-1 and set(new)==q)
    def step(opening,x,y):
        name,rec,k=actions[opening,1 if y is None else 2]
        args=[None]*(len(rec)-1)
        args[rec[k]]=x
        if y is not None:args[rec[3-k]]=y
        return (name,tuple(args))
    path=[]
    for x,a,b in method(obj,old,new):
        path.extend([step(True,x,a),step(False,x,b)])
    return path

def permute(model,rng):
    vocab=sorted({a[0] for r in model.values() for a in r.add|r.delete|r.pre})
    rng.shuffle(vocab)
    code={s:'p'+str(i) for i,s in enumerate(vocab)}
    names=sorted(model)
    rng.shuffle(names)
    out={}
    undo={}
    for i,name in enumerate(names):
        r=model[name]
        p=list(range(r.n))
        rng.shuffle(p)
        def trans(facts):return frozenset((code[a[0]],*(p[j] for j in a[1:])) for a in facts)
        new='a'+str(i)
        out[new]=Rule(r.n,*(trans(a) for a in [r.pre,r.add,r.delete,r.forbid]))
        undo[new]=(name,p)
    def rel(facts):return frozenset((code[a[0]],*a[1:]) for a in facts)
    def restore(plan):
        return [(undo[name][0],tuple(args[j] for j in undo[name][1])) for name,args in plan]
    def task(t):return t[0],rel(t[1]),rel(t[2])
    return out,task,restore

def run(base):
    native={x['file']:x for x in csv.DictReader((HERE.parent/'native'/'paths.csv').open()) if x['domain']=='blocks'}
    counts=Counter()
    rng=random.Random(20519)
    stats=Counter()
    twin=[]
    for domain in ['blocks','ferry','gripper','miconic']:
        files,env,m,_=source(base,domain)
        specs=list(discover(m))
        counts[domain]=len(specs)
        if not specs:continue
        spec,=specs
        for name in m:
            assert not list(discover({a:b for a,b in m.items() if a!=name}))
            stats['deleted']+=1
        # Fully arbitrary identifier and operator-slot permutations, deterministic sample.
        for _ in range(32):
            model,rel,restore=permute(m,rng)
            alt,=discover(model)
            twin.append((alt,rel,restore))
        for _,p in files[8:]:
            task=problem(p)
            obj,s,g=task
            stats['tasks']+=1
            for method in [build,release]:
                path=solve(spec,task,method)
                if method==build:
                    assert hashlib.sha256(repr(path).encode()).hexdigest()==native[p.name]['plan_sha256']
                    for aux,rel,restore in twin:
                        assert path==restore(solve(aux,rel(task),build))
                        stats['permutation_checks']+=1
                a=b=s
                for op,args in path:
                    a=env_step(bind(m[op],args),a)
                    b=env_step(bind(env[op],args),b)
                    assert a==b
                assert g<=a
                stats[method.__name__+'_calls']+=len(path)
                stats[method.__name__+'_within256']+=int(len(path)<=256)
            assert hashlib.sha256(repr(sorted(b)).encode()).hexdigest()==native[p.name]['state_sha256']
    assert stats['tasks']==len(native)
    return dict(interfaces=counts,checks=stats)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=2))
