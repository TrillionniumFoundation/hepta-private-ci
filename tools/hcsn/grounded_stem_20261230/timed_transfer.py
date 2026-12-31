"""Differentiate a timed parent using training counts alone and reversible, physical HIA edits."""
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

def normal(raw):
    # Logical mask only. The physical legacy payload stays byte-identical.
    view=raw.copy()
    need(view[160:176,34].tolist()==[10,11,3,8,5,9,1,4,6,8,1,4,2,5,1,2],'hand prior')
    need(np.all(view[160:176,34:36].sum(axis=1)==12),'total')
    view[160:176,36:46]=0
    return view

def expand(path,train):
    np.seterr(over='raise',invalid='raise')
    need(len(train)==9,'training windows')
    counts=[row['full'] for row in train]
    for matrix in counts:
        need(len(matrix)==64 and all(0<=y<=x<=n for n,x,y in matrix),'examples')
    points=sum(n for a in counts for n,_,_ in a)
    need(points<=65536,'capacity')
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
        d,q,e,z=s.predict(op,t,feed,arms)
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
    return dict(parent=pin,points=points,steps=steps,restored=len(steps),protected=latent.size,
        wrote=sum(v['writes'] for v in steps),folds=scores,controller=details,policy=policy,
        trace=sha(trace),forecasts={k:sha(v) for k,v in end.items()},readout=sha(result))
if __name__=='__main__':
    packets=json.load(sys.stdin)
    need(type(packets) is list,'training only')
    print(json.dumps(expand(Path(sys.argv[1]),packets),sort_keys=True,separators=(',',':')))
