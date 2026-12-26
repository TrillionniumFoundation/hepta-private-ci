"""Exhaust all three-state abstractions. Compare with original environment trajectories."""
import itertools,json,sys,hashlib,tempfile,random
from pathlib import Path
from functools import lru_cache
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'menu'))
from choose import (World,DOMAINS,problem,ground,applicable,env_step,lift,History,state,select,choose,
                    encode,receive,collect,fit,score,totals,certify,compile_solver,fingerprint)
from replay import PIN
import subprocess

# Empty without an available load, empty with a load, loaded.
TYPES=({2:6},{0:5,2:6},{1:4,2:5})

def prove(fn):
    records=Counter()
    def visit(t,r,current,first,history,cap):
        if t==4:
            seen=0
            for states,act in history:
                for state0,a in zip(states,act):
                    if a==0:seen|=1
                    if a==1:seen|=2
                    if a==2 and state0==2:seen|=4
            records[seen]+=1
            return
        rows=[TYPES[b] for b in current]
        h=History()
        for _,a in history:
            for j,s in enumerate(a):h.observe(j,s)
        order=[(r+t+j)%4 for j in range(4)]
        use,*_=choose(rows,h,order,'past',cap,fn)
        fresh=cap.copy()
        next_states=[]
        for j,v in enumerate(use):
            fresh[v]=min(fresh.get(v,7),rows[j][v])
            if v==0 or (v==2 and current[j]==2):
                next_states.append([2])
            elif v==1 or (t==0 and current[j]==0):
                next_states.append([1])
            else:
                next_states.append([0,1])
        for future in itertools.product(*next_states):
            visit(t+1,r,future,first,history+[(current,use)],fresh)
    for r in range(4):
        for first in itertools.product([0,1],repeat=4):
            visit(0,r,first,first,[],{})
    return dict(sorted(records.items()))

def eligible(s,codes):
    if len({name for name,args in codes})!=1:return None
    pairs={(a,b) for _,a,b in (f for f in s if len(f)==3)}
    if not all(len(args)==2 and args in pairs and args[::-1] in pairs for name,args in codes):return None
    count=Counter(x for a,b in pairs for x in (a,b))
    return [(len(lift(s,args)),-sum(count[x] for x in args)) for _,args in codes]

def episode(w,sel,rep,fn,menu,wire):
    rng=state(w,rep)
    extra=[random.Random(f'bind/{w.name}/{rep}/{j}') for j in range(4)]
    prev=now=[w.states[i] for i in sel]
    h=History()
    cap={}
    log=[]
    for t in range(4):
        frame=bytes(wire(i,s) for i,s in zip(sel,now))
        rows=receive(frame,len(w.symbols))
        a,*_=choose(rows,h,[(rep+t+j)%4 for j in range(4)],'past',cap,fn)
        dest=[]
        for j,v in enumerate(a):
            s=now[j]
            options=menu(sel[j],s)
            codes=[key for key,_,_ in options]
            k=rng[j].choice([i for i,(name,_) in enumerate(codes) if w.symbols[v]==name])
            values=None if t else eligible(s,codes)
            if values is not None:
                best=min(values)
                taken=k if values[k]==best else extra[j].choice([i for i,z in enumerate(values) if z==best])
            else:
                taken=select(prev[j],s,codes,k,'join',extra[j])
            event=options[taken]
            dest.append(event[2])
            if rows[j][v]:
                assert rows[j][v]==min(6,max(1,len(lift(s,event[0][1]))))
                cap[v]=min(cap.get(v,7),rows[j][v])
            h.observe(j,v)
            log.append(event)
        prev,now=now,dest
    return log

def run(base,d,fn,binary,pool):
    w=World(base,d)
    tasks=[problem(p) for _,p in w.files[:8]]
    w.states=[s for _,s,_ in tasks]
    atoms=[list(ground(w.env,obj,s)) for obj,s,_ in tasks]
    ids={k:i for i,k in enumerate(w.symbols)}
    @lru_cache(maxsize=8192)
    def menu(j,s):
        return [(k,s,v) for k,op in atoms[j] if applicable(op,s) and (v:=env_step(op,s))!=s]
    @lru_cache(maxsize=8192)
    def wire(j,s):
        return encode([k for k,_,_ in menu(j,s)],ids,s)
    selected=[]
    for j,s in enumerate(w.states):
        opts=menu(j,s)
        val=eligible(s,[key for key,_,_ in opts])
        if val is not None:
            selected.append(j)
            for k,z in enumerate(val):
                if z==min(val):
                    assert any(key[0]=='board' for key,_,_ in menu(j,opts[k][2]))
    if d=='ferry':assert w.symbols==['board','debark','sail']
    panel=[problem(p) for _,p in w.files[8:] if len(problem(p)[0])<=32]
    models={}
    records=[]
    for i,group in enumerate(itertools.combinations(range(8),4)):
        for b in range(64):
            log=episode(w,group,4705+i*64+b,fn,menu,wire)
            m=fit(collect(log))
            canonical=tuple(sorted(m.items()))
            if canonical not in models:
                vals=totals(pool.map(lambda p:score(binary,w.env,p,m),panel))
                canonical_digest=fingerprint(m)
                models[canonical]=(canonical_digest,vals[0],vals[3])
            records.append(models[canonical])
    print(d,len(records),len(models),file=sys.stderr,flush=True)
    return selected,len(panel),records

def main(base,repo):
    assert subprocess.check_output(['git','-C',base,'rev-parse','HEAD'],text=True).strip()==PIN
    with tempfile.TemporaryDirectory() as tmp,ThreadPoolExecutor(2) as pool:
        fn,meta=certify(repo,Path(tmp))
        paths=prove(fn)
        print(paths,file=sys.stderr,flush=True)
        binary=compile_solver(tmp)
        data=[run(base,d,fn,binary,pool) for d in DOMAINS]
        out={d:dict(initial=j,n=n,models=dict(Counter(a for a,_,_ in z)),
                    baseline=dict(Counter(b for _,b,_ in z)),compose=dict(Counter(c for _,_,c in z)))
             for d,(j,n,z) in zip(DOMAINS,data)}
        totals_all=Counter(sum(r[2] for r in row) for row in zip(*(z for _,_,z in data),strict=True))
        print(json.dumps(dict(native=meta,abstract=paths,panel=out,combined=totals_all,
              digest=hashlib.sha256(json.dumps(data,separators=(',',':')).encode()).hexdigest()),indent=2,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main(*sys.argv[1:])
