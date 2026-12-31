"""Grouped replay of the same HIA programs. No update is allowed to cross a context."""
from pathlib import Path
from copy import copy
import sys,json,hashlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import timed_cell as clock
from timed_cell import h,f,need,bits,model,SOURCE
import star_bank as s
from star_bank import POL,ZONE,DATA
HERE=Path(__file__).resolve().parent
def sha(value):
    return hashlib.sha256(json.dumps(value,separators=(',',':')).encode('ascii')).hexdigest()

from timed_transfer import normal
def plan(rows):
    need(type(rows) is list and len(rows)==64,'shape')
    for v in rows:
        need(type(v) is list and len(v)==3 and all(type(x) is int for x in v),'counters')
        need(0<=v[2]<=v[1]<=v[0]<=65536,'nested')
    groups=[]
    load=0
    for i in range(8):
        delta=sum(n for n,_,_ in rows[8*i:8*i+8])
        need(delta<=65536,'context')
        if i==0 or load+delta>65536:
            groups.append([])
            load=0
        groups[-1].append(i)
        load+=delta
    return groups
def grouped(op,field,feed,picks,ctx):
    old,_=s.unpack(field)
    plan(feed)
    updated=[[x+y for x,y in zip(a,b,strict=True)] for a,b in zip(old,feed,strict=True)]
    groups=plan(updated)
    logical=np.full((64,18),-1,dtype=np.int64)
    q,e=[None]*64,[None]*64
    graphs=set()
    trace=[]
    for group in groups:
        selected=[i//8 in group for i in range(64)]
        # Same 64-address representation. Only unrelated contexts become empty.
        view=field.copy()
        for i,keep in enumerate(selected):
            if not keep:
                view[DATA.start+9*i:DATA.start+9*i+9,:2]=0
        local=[x if keep else [0,0,0] for x,keep in zip(feed,selected,strict=True)]
        d,result,experts,graph=s.predict(op,view,local,picks)
        graphs.add(graph)
        trace.append([group,sum(updated[i][0] for i,keep in enumerate(selected) if keep)])
        for i,keep in enumerate(selected):
            if keep:
                need(q[i] is None,'duplicate')
                logical[i]=d[9*i:9*i+9].reshape(-1)
                q[i],e[i]=result[i],experts[i]
                need(e[i][2*picks[i//8]:2*picks[i//8]+2]==q[i],'policy')
    need(len(graphs)==1 and all(q) and all(e),'coverage')
    d=logical.reshape(576,2)
    need(np.array_equal(s.encode(updated),d),'stored digits')
    ctx.append(dict(trace=trace,graph=next(iter(graphs))))
    return d,q,e
def controls():
    r=[[0,0,0] for _ in range(64)]
    for j in range(8):
        r[8*j]=[65536,12,0]
    need(plan(r)==[[j] for j in range(8)],'boundary')
    r[2]=[1,0,0]
    try:
        plan(r)
    except ValueError as e:
        need(str(e)=='context','specific')
    else:
        raise ValueError('unsafe context')
def expand(path,train):
    np.seterr(over='raise',invalid='raise')
    need(len(train)==9,'training windows')
    counts=[row['full'] for row in train]
    for matrix in counts:
        need(len(matrix)==64 and all(0<=y<=x<=n for n,x,y in matrix),'examples')
    points=sum(n for a in counts for n,_,_ in a)
    controls()
    for matrix in counts:
        plan(matrix)
    plan([[sum(t[j][i] for t in counts) for i in range(3)] for j in range(64)])
    ctx=[]
    parent=model.bind(path)
    base,_=clock.attach(parent)
    pin=base.digest()
    need(pin==h.frozen('timed_cell.json')['output'],'timer')
    obj=copy(base)
    obj.w=dict(base.w)
    obj.w['blocks.0.out.weight']=f.matrix(base).copy()
    init=f.read(base)[0]
    truth,_,latent=h.read(base)
    timer=clock.read(base)[0]
    action=base.actions()
    steps=[]
    versions=[init]
    def commit(tag,data):
        edits=f.install(obj,versions[-1],data)
        fresh,err=f.read(obj)
        need(np.array_equal(fresh,data),'digits')
        old,_,now=h.read(obj)
        need(bits(now,latent)==0 and np.array_equal(old,truth),'locality')
        need(np.array_equal(clock.read(obj)[0],timer) and obj.actions()==action,'old readouts')
        versions.append(fresh)
        steps.append(dict(tag=tag,writes=edits,pin=obj.digest(),err=err))
        t=normal(old)
        t[ZONE,:2]=fresh
        return t
    op,details=s.compiled()
    s.controls(op)
    choose,policy=s.compile_vm(s.VM)
    empty=[[0]*4 for _ in range(8)]
    blank=[[0]*3 for _ in range(64)]
    got=commit('seed',np.vstack([s.encode(counts[0]),s.policy(empty)]))
    trace=[]
    scores=[]
    def forecast(t,feed,arms):
        d,q,e=grouped(op,t,feed,arms,ctx)
        need(all(0<b<=a<2**32 for a,b in q),'nesting')
        return d,q,e
    for i in range(1,9):
        arms,_=s.choose(choose,got,empty)
        trace.append(dict(weights=s.unpack(got)[1],picks=arms))
        d,q,e=forecast(got,counts[i],arms)
        got=commit('count'+str(i),np.vstack([d,got[POL,:2]]))
        again,y,ex=forecast(got,blank,arms)
        need(np.array_equal(again,d) and y==q and ex==e,'no feedback')
        scores.append(sha([q,e]))
        if i<8:
            votes=s.awards(e,counts[i+1])
            old,u=s.choose(choose,got,votes)
            need(old==arms,'chronology')
            got=commit('votes'+str(i),np.vstack([d,u]))
    end={k:[v[2*j:2*j+2] for v in e] for j,k in enumerate(['fixed24','fixed8','fixed72','carry'])}
    end['adaptive']=q
    got=commit('fixed8',np.vstack([got[DATA,:2],s.policy([[0,1,0,0]]*8)]))
    picks,_=s.choose(choose,got,empty)
    _,result,_=forecast(got,blank,picks)
    need(picks==[1]*8 and result==end['fixed8'],'fixed')
    for j in reversed(range(len(steps))):
        f.install(obj,versions[j+1],versions[j])
        need(obj.digest()==(steps[j-1]['pin'] if j else pin),'undo')
    need(base.digest()==obj.digest()==pin and parent.digest()==h.frozen('timed_cell.json')['source'],'ancestry')
    SOURCE.check()
    return dict(grouped=ctx,parent=pin,points=points,steps=steps,restored=len(steps),protected=latent.size,
        wrote=sum(v['writes'] for v in steps),folds=scores,controller=details,policy=policy,
        trace=sha(trace),forecasts={k:sha(v) for k,v in end.items()},readout=sha(result))
if __name__=='__main__':
    packets=json.load(sys.stdin)
    need(type(packets) is list,'training only')
    print(json.dumps(expand(Path(sys.argv[1]),packets),sort_keys=True,separators=(',',':')))
