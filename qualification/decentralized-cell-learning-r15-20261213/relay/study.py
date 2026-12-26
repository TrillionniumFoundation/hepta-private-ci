"""Local relational tie breaks with no extra fields on the wire."""
import collections,hashlib,itertools,json,sys,tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'binding'))
from bindings import History,World,lift,ground,applicable,env_step,problem,state,coordinated,assign,receive
from kernel import certify
from replay import score,totals,compile_solver,DOMAINS,PIN
from solver import collect,fit,fingerprint
import subprocess

def select(prev,s,codes,k,method,rng):
    if method not in ('min','join','anti','all'):
        raise ValueError(method)
    pool=[i for i,c in enumerate(codes) if c[0]==codes[k][0]]
    if len(pool)==1:
        return k
    focus=set()
    if method!='min':
        fresh=s if method=='all' else (s-prev if prev<=s else set())
        pivots={f[1] for f in fresh if len(f)==2}
        for f in s:
            if len(f)!=3:continue
            if f[1] in pivots:focus.add(f[2])
            if f[2] in pivots:focus.add(f[1])
    def value(i):
        args=codes[i][1]
        return len(lift(s,args)),(1 if method=='anti' else -1)*len(focus.intersection(args))
    rates={i:value(i) for i in pool}
    best=min(rates.values())
    return k if rates[k]==best else rng.choice([i for i in pool if rates[i]==best])

def trial(w,r,method,native,joint):
    import random
    h=History()
    stream=state(w,r)
    extra=[random.Random(f'bind/{w.name}/{r}/{j}') for j in range(4)]
    ids={k:i for i,k in enumerate(w.symbols)}
    prev=list(w.initial)
    now=list(prev)
    logs=[[] for _ in range(4)]
    for t in range(4 if joint else 16):
        opts=[w.menu(j,s) for j,s in enumerate(now)]
        keys=[[x[0] for x in row] for row in opts]
        if joint:
            wire=bytes(sum(1<<a for a in {ids[k] for k,_ in row}) for row in keys)
            chosen,_,_=assign(h,receive(wire,len(ids)),[(r+t+j)%4 for j in range(4)],'optimal',native)
        for j,codes in enumerate(keys):
            if joint:
                allowed=[i for i,(k,_) in enumerate(codes) if ids[k]==chosen[j]]
            else:
                counts=collections.Counter(x[0][0] for x in logs[j])
                pairs=collections.Counter((a[0][0] if a else None,b[0][0]) for a,b in zip([None]+logs[j],logs[j]))
                last=logs[j][-1][0][0] if logs[j] else None
                rank=[(pairs[last,k],counts[k]) for k,_ in codes]
                best=min(rank)
                allowed=[i for i,v in enumerate(rank) if v==best]
            k=stream[j].choice(allowed)
            i=select(prev[j],now[j],codes,k,method,extra[j])
            assert codes[i][0]==codes[k][0]
            action=opts[j][i]
            logs[j].append(action)
            prev[j],now[j]=now[j],action[2]
            if joint:h.observe(j,chosen[j])
    return logs

def arms(w,r,native,check):
    def flatten(records):
        return [e for row in zip(*records,strict=True) for e in row][:16]
    for m in ['min','join','anti','all']:
        data=flatten(trial(w,r,m,native,True))
        if check and m=='min':
            assert data==list(coordinated(w,r,'optimal','min',native))[:16]
        yield 'joint_'+m,data
    for m in ['min','join']:
        logs=trial(w,r,m,native,False)
        if check and m=='min':
            from bindings import local_walks
            assert logs==[l[:16] for l in local_walks(w,r,'min')]
        yield 'local_'+m,flatten(logs)
        for j,seq in enumerate(logs):
            yield f'site{j}_'+m,seq

def runs():
    for k in (0,4):
        for rep in range(1089,1345):
            yield str(k),tuple(range(k,k+4)),rep
    for j,group in enumerate(itertools.combinations(range(8),4)):
        for rep in range(16):
            yield 'mix',group,1345+16*j+rep

def domain(base,d,native,binary,pool):
    w=World(base,d)
    tasks=[problem(p) for _,p in w.files[:8]]
    atoms=[list(ground(w.env,obj,s)) for obj,s,_ in tasks]
    @lru_cache(maxsize=4096)
    def menu(idx,s):
        return [(k,s,v) for k,op in atoms[idx] if applicable(op,s) and (v:=env_step(op,s))!=s]
    panel=[problem(p) for tag,p in w.files[8:] if tag<=32]
    cut=len(panel)
    panel+=[problem(p) for tag,p in w.files[8:] if tag>32 and len(problem(p)[0])<=32]
    models={}
    rows=[]
    for flag,selection,r in runs():
        w.initial=[tasks[i][1] for i in selection]
        w.menu=lambda j,s:menu(selection[j],s)
        for kind,log in arms(w,r,native,r in (1089,1344,1345)):
            assert len(log)==16
            m=fit(collect(log))
            key=tuple(sorted(m.items()))
            if key not in models:
                vals=list(pool.map(lambda task:score(binary,w.env,task,m),panel))
                a=totals(vals[:cut])
                b=totals(vals)
                missing=len(set(w.env)-set(m))
                extra=sum(len(op.pre-w.env[k].pre) for k,op in m.items())
                models[key]=(fingerprint(m),a[0],a[3],b[0],b[3],missing,extra)
            rows.append(models[key])
    print(d,len(rows),len(models),file=sys.stderr,flush=True)
    return rows

def combine(data):
    summary={}
    counts={}
    groups=collections.defaultdict(list)
    arena=collections.defaultdict(list)
    n=0
    labels=['joint_'+m for m in ('min','join','anti','all')]
    for m in ('min','join'):
        labels+=['local_'+m]+[f'site{j}_'+m for j in range(4)]
    for flag,sel,r in runs():
        record={}
        for k in labels:
            metrics=totals([rows[n][1:] for rows in data])
            n+=1
            record[k]=metrics
            groups[flag,k].append(metrics)
            arena[flag,k,sel].append(metrics[1])
        for m in ('min','join'):
            vals=[record[f'site{j}_'+m] for j in range(4)]
            groups[flag,'oracle_'+m].append(max(vals,key=lambda v:v[1]))
            arena[flag,'oracle_'+m,sel].append(max(v[1] for v in vals))
    assert all(len(rows)==n for rows in data)
    for flag,k in groups:
        z=groups[flag,k]
        means=[sum(x)/len(x) for (a,b,_),x in arena.items() if (a,b)==(flag,k)]
        diff=[a[1]-b[1] for a,b in zip(groups[flag,'joint_join'],z,strict=True)]
        summary.setdefault(flag,{})[k]=dict(n=len(z),sum=totals(z),perfect=sum(row[1]==123 for row in z),
            all_corrected=sum(row[3]==127 for row in z),worst_group_mean=min(means),
            full_groups=sum(v==123 for v in means),comparison=[sum(x>0 for x in diff),sum(x==0 for x in diff),sum(x<0 for x in diff)])
    return dict(digest=hashlib.sha256(json.dumps(data,separators=(',',':')).encode()).hexdigest(),
                records=n,by_population=summary)

def main(base,repo):
    assert subprocess.check_output(['git','-C',base,'rev-parse','HEAD'],text=True).strip()==PIN
    with tempfile.TemporaryDirectory() as td,ThreadPoolExecutor(2) as pool:
        native,meta=certify(repo,Path(td))
        binary=compile_solver(td)
        result=combine([domain(base,d,native,binary,pool) for d in DOMAINS])
        result['compiler']=meta
        return json.dumps(result,sort_keys=True,indent=2)+'\n'

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    result=main(*sys.argv[1:3])
    if '--verify' in sys.argv:
        assert (D/'results.json').read_text()==result
    else:
        print(result,end='')
