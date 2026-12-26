"""Transmit a compact menu to discourage redundant precondition intersections."""
import itertools,sys,collections,hashlib,json,tempfile
from pathlib import Path
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'relay'))
from study import (state,History,assign,select,World,problem,ground,applicable,env_step,lift,
                   trial,DOMAINS,fit,collect,fingerprint,score,totals,certify,compile_solver)

def alphabet():
    words=[]
    for n in range(1,5):
        for ids in itertools.combinations(range(4),n):
            for size in itertools.product(range(1,7) if n<=2 else [0],repeat=n):
                words.append(tuple(zip(ids,size)))
    assert len(set(words))==len(words)==245
    return words
WORDS=alphabet()
CODES={w:i for i,w in enumerate(WORDS)}
def encode(opts,ids,s):
    values={}
    for a,args in opts:
        j=ids[a]
        v=max(1,min(6,len(lift(s,args))))
        values[j]=min(v,values.get(j,6))
    if len(values)>2:
        values=dict.fromkeys(values,0)
    return CODES[tuple(sorted(values.items()))]

def receive(frame,n):
    if len(frame)!=4 or any(b>=len(WORDS) for b in frame):raise ValueError('wire')
    rows=[dict(WORDS[b]) for b in frame]
    if any(max(r)>=n for r in rows):raise ValueError('type')
    return rows

def choose(rows,h,order,mode,cap,fn):
    base,_,old=assign(h,[list(r) for r in rows],order,'optimal',fn)
    default=tuple(base[j] for j in range(4))
    if mode=='base':return default,old,old,0
    def key(x):
        best={}
        for v,opts in zip(x,rows,strict=True):
            if opts[v]:
                best[v]=min(best.get(v,7),opts[v])
        saving=sum((cap[v] if v in cap else 7)-z for v,z in best.items()
                   if (mode=='round' or v in cap) and z<cap.get(v,7))
        new=len({(h.last[j],v) for j,v in enumerate(x) if h.pairs[h.last[j],v]==0})
        return (sum(h.count[v]==0 for v in set(x)),saving,new,-sum(v!=b for v,b in zip(x,default)))
    winner=max(itertools.product(*rows),key=key)
    assert key(winner)>=key(default) and key(winner)[2]<=old
    return winner,old,key(winner)[2],int(winner!=default)

def walk(w,r,mode,fn,lookup):
    import random
    now=list(w.initial)
    prev=list(now)
    ids={k:i for i,k in enumerate(w.symbols)}
    extra=[random.Random(f'bind/{w.name}/{r}/{j}') for j in range(4)]
    rng=state(w,r)
    h=History()
    cap={}
    log=[]
    loss=changes=0
    for t in range(4):
        menus=[w.menu(j,s) for j,s in enumerate(now)]
        keys=[[o[0] for o in menu] for menu in menus]
        frame=bytes(lookup(j,s) for j,s in enumerate(now))
        rows=receive(frame,len(ids))
        order=[(r+t+j)%4 for j in range(4)]
        a,b,u,c=choose(rows,h,order,mode,cap,fn)
        loss+=b-u
        changes+=c
        for j,v in enumerate(a):
            codes=keys[j]
            k=rng[j].choice([i for i,(name,_) in enumerate(codes) if ids[name]==v])
            i=select(prev[j],now[j],codes,k,'join',extra[j])
            event=menus[j][i]
            assert ids[event[0][0]]==v
            if rows[j][v]:
                assert rows[j][v]==min(6,max(1,len(lift(now[j],codes[i][1]))))
                cap[v]=min(cap.get(v,7),rows[j][v])
            h.observe(j,v)
            prev[j],now[j]=now[j],event[2]
            log.append(event)
    return log,loss,changes

def experiment(base,d,fn,binary,pool):
    w=World(base,d)
    tasks=[problem(p) for _,p in w.files[:8]]
    atoms=[list(ground(w.env,obj,s)) for obj,s,_ in tasks]
    ids={k:i for i,k in enumerate(w.symbols)}
    @lru_cache(maxsize=8192)
    def menu(j,s):
        return [(k,s,v) for k,op in atoms[j] if applicable(op,s) and (v:=env_step(op,s))!=s]
    @lru_cache(maxsize=8192)
    def wire(j,s):
        return encode([k for k,_,_ in menu(j,s)],ids,s)
    panel=[problem(p) for tag,p in w.files[8:] if tag<=32]
    cut=len(panel)
    panel.extend(problem(p) for tag,p in w.files[8:] if tag>32 and len(problem(p)[0])<=32)
    seen={}
    cases=[]
    for offset,group in enumerate(itertools.combinations(range(8),4)):
        w.initial=[tasks[i][1] for i in group]
        w.menu=lambda j,s:menu(group[j],s)
        lookup=lambda j,s:wire(group[j],s)
        for stage,b,n in [('old',1345,16),('new',2465,32)]:
            for x in range(n):
                r=b+n*offset+x
                for mode in ('base','past','round'):
                    log,loss,changes=walk(w,r,mode,fn,lookup)
                    if mode=='base' and x==0:
                        assert log==[e for col in zip(*trial(w,r,'join',fn,True)) for e in col]
                    model=fit(collect(log))
                    key=tuple(sorted(model.items()))
                    if key not in seen:
                        vs=list(pool.map(lambda p:score(binary,w.env,p,model),panel))
                        a=totals(vs[:cut])
                        z=totals(vs)
                        seen[key]=(a[0],a[3],z[0],z[3],len(set(w.env)-set(model)),
                            sum(len(op.pre-w.env[k].pre) for k,op in model.items()),fingerprint(model))
                    cases.append((stage,offset,r,mode,loss,changes,*seen[key]))
    print(d,len(cases),len(seen),file=sys.stderr,flush=True)
    return cases

def aggregate(data):
    out={}
    labels=collections.defaultdict(list)
    origins=collections.defaultdict(list)
    for batch in zip(*data,strict=True):
        assert len({e[:4] for e in batch})==1
        stage,j,r,mode=batch[0][:4]
        vals=totals([row[4:-1] for row in batch])
        labels[stage,mode].append(vals)
        origins[stage,mode,j].append(vals[3])
    for (stage,k),rows in labels.items():
        means=[sum(v)/len(v) for (s,t,_),v in origins.items() if (s,t)==(stage,k)]
        assert len(means)==70
        delta=[a[3]-b[3] for a,b in zip(rows,labels[stage,'base'],strict=True)]
        out.setdefault(stage,{})[k]=dict(totals=totals(rows),n=len(rows),worst=min(means),
            full=sum(v==123 for v in means),perfect=sum(v[3]==123 for v in rows),
            corrected=sum(v[5]==127 for v in rows),pairs=[sum(x>0 for x in delta),sum(x==0 for x in delta),sum(x<0 for x in delta)])
    assert out['old']['base']['totals'][2:]==tuple(json.loads((D.parent/'relay/results.json').read_text())['by_population']['mix']['joint_join']['sum'])
    return dict(tables=out,records=sum(len(x) for x in labels.values()),
                digest=hashlib.sha256(json.dumps(data,separators=(',',':')).encode()).hexdigest())

def main(base,repo):
    for i,row in enumerate(WORDS):
        assert receive(bytes([i]*4),4)==[dict(row)]*4 and CODES[row]==i
    for i in range(len(WORDS),256):
        try:receive(bytes([i]*4),4)
        except ValueError:continue
        raise AssertionError
    with tempfile.TemporaryDirectory() as tmp,ThreadPoolExecutor(2) as pool:
        fn,meta=certify(repo,Path(tmp))
        binary=compile_solver(tmp)
        result=aggregate([experiment(base,d,fn,binary,pool) for d in DOMAINS])
    result['native']=meta
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    main(*sys.argv[1:])
