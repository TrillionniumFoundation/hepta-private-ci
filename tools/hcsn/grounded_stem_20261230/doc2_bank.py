"""Replay target-only and transferred forecasts from the same read-only STAR parent."""
from pathlib import Path
from copy import copy
import sys,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import star_bank as s
import star_front as f
import star_load
from star_front import h,need,DATA,ZONE,POL,SOURCE,bits

def split(parent):
    child=copy(parent)
    child.w=dict(parent.w)
    child.w['blocks.0.out.weight']=f.matrix(parent).copy()
    need(not np.shares_memory(f.matrix(parent),f.matrix(child)),'isolation')
    need(all(not x.flags.writeable for x in parent.w.values()),'read-only')
    return child

def play(binary,history):
    need(type(history) is list and len(history)==9,'training only')
    need([w['hi'] for w in history]==[512,1024]+[1374+350*i for i in range(7)],'ends')
    np.seterr(over='raise',invalid='raise')
    parent=star_load.bind(binary)
    source,src_policy=star_load.serve(parent)
    pin=parent.digest()
    child=split(parent)
    ordinary,_,ref=h.read(parent)
    old,err=f.read(parent)
    actions=parent.actions()
    steps=[]
    states=[old]
    op,check=s.compiled()
    s.controls(op)
    select,policy=s.compile_vm(s.VM)
    def replace(data,label):
        old=states[-1]
        n=f.install(child,old,data)
        fresh,e=f.read(child)
        need(np.array_equal(fresh,data),'cold payload')
        base,_,z=h.read(child)
        need(np.array_equal(base,ordinary) and bits(z,ref)==0,'old service')
        need(child.actions()==actions,'ACT')
        steps.append(dict(writes=n,tag=label,pin=child.digest(),error=e))
        states.append(fresh)
        out=base.copy()
        out[ZONE,:2]=fresh
        return out
    initial=np.vstack([s.encode(history[0]['full']),s.policy([[0]*4 for _ in range(8)])])
    got=replace(initial,'start')
    rounds=[]
    for j in range(8):
        choices,_=s.choose(select,got,[[0]*4 for _ in range(8)])
        counts,q,_,_=s.predict(op,got,history[j+1]['full'],choices)
        got=replace(np.vstack((counts,got[POL,:2])),'feedback'+str(j))
        # All candidate probabilities read after this update. No future outcome used.
        stored,out,experts,graph=s.predict(op,got,[[0]*3 for _ in range(64)],choices)
        need(np.array_equal(stored,counts) and out==q,'physical')
        transferred=[]
        for i,row in enumerate(counts.reshape(64,18).tolist()):
            v=op(row+[0]*3+source[i]+[0])
            need(v[:18]==row,'no extra count')
            transferred.append(v[21:23])
        rounds.append(dict(picks=choices,adaptive=out,transfer=transferred,
            carry=[v[6:8] for v in experts],fixed8=[v[2:4] for v in experts],prior=graph))
        if j<7:
            verdict=s.awards(experts,history[j+2]['full'])
            same,pref=s.choose(select,got,verdict)
            need(same==choices,'causal')
            got=replace(np.vstack((counts,pref)),'votes'+str(j))
    final=child.digest()
    # Explicit counterfactual. Only change the eight choices. No labels are consulted.
    static=s.policy([[0,1,0,0] for _ in range(8)])
    got=replace(np.vstack((got[DATA,:2],static)),'fixed8')
    actual,force=star_load.serve(child)
    need(force==[1]*8 and actual==rounds[-1]['fixed8'],'fixed')
    sid=child.digest()
    digits=states[-1].ravel().tolist()
    for j in reversed(range(len(steps))):
        f.install(child,states[j+1],states[j])
        need(child.digest()==(steps[j-1]['pin'] if j else pin),'restore')
    need(child.digest()==parent.digest()==pin and np.array_equal(f.read(child)[0],old),'unchanged')
    SOURCE.check()
    return dict(source=source,parent=pin,source_policy=src_policy,terminal=final,fixed=sid,
       steps=steps,rounds=rounds,digits=digits,split=check,policy=policy,undone=len(steps),validation_read=0)

if __name__=='__main__':
    print(json.dumps(play(Path(sys.argv[1]),json.load(sys.stdin)),sort_keys=True,separators=(',',':')))
