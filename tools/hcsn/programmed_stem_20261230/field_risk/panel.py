"""Reproduce only the three previously scored panels on a common four-label interface."""
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))

import numpy as np
from intent.evaluate import read, digest
from intent.weights import tokenize, drive, load, TASKS
from intent.route import select,state_scores
from intent_field.evaluate import full
from intent_field.field import CHILDREN, WORK, RESERVE, SCREEN, weights
from cross_intent.scope import MAP, SELECTED, scope
from stem import recurrent

ALLOWED = tuple(TASKS.index(s) for s in SELECTED)
CUT,W=weights()
MODEL=load()
ARMS=("theta_q48","no_theta")
GATES=("plain","gated")
PANELS=("known700","known13765","known5500")


def check(ok):
    if not ok:
        raise ValueError("row, score or source mismatch")


def rows(valid,large,cross):
    development,_=read(valid)
    seen=set(tuple(tokenize(s)) for s,_ in development)
    bigger=[(s,y) for s,y in full(large) if tuple(tokenize(s)) not in seen]
    bigger.sort(key=lambda row:digest(b'new-commands-v1\0'+row[0].encode()))
    data={}
    for row in json.loads((ROOT/"cross_intent/SOURCES.json").read_bytes())["files"]:
        raw=(cross/Path(row["path"]).name).read_bytes()
        check(len(raw)==row["size"] and sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==row["sha"])
        if row["path"].endswith("data_full.json"):
            doc=json.loads(raw)
            data={k:doc[k] for k in ("test","oos_test")}
            del doc
    check(len(Counter(k for s,k in data["test"]))==150 and
          set(Counter(k for s,k in data["test"]).values())=={30})
    clinc=[(s,TASKS.index(MAP[k]) if k in MAP else -1) for s,k in data["test"]]
    check(len(data["oos_test"])==1000 and all(k=="oos" for s,k in data["oos_test"]))
    clinc.extend((s,-2) for s,_ in data["oos_test"])
    check(list(map(len,(development,bigger,clinc)))==[700,13765,5500])
    return dict(zip(PANELS,[development,bigger,clinc]))


def batch(events):
    # Same Q48 transition as hia48. The high quotient uses host int64.
    n,l,_=events.shape
    seq=np.stack([events,-events]).reshape(2*n,l,7)*MODEL["scale"]
    trace,calls=recurrent(seq,backend="q48",dt=MODEL["dt"])
    check(calls==0)
    pos,neg=trace.reshape(2,n,l,3,7)
    parts=pos-neg
    decay=1+MODEL["early"]*np.exp(-np.arange(l)/4.)
    all_scores=[]
    for k in (3,2):
        w=np.array(MODEL["readout"][:k])
        event=(parts[:,:,:k,:]*(w/w.sum())[None,None,:,None]).sum(2)
        f=event*decay[None,:,None]
        all_scores.append(MODEL["peak"]*f.max(1)+MODEL["total"]*f.sum(1))
    return np.stack(all_scores)


def classify(x):
    top=x.max(-1)
    near=(abs(x-top[...,None])<1e-10).sum(-1)
    return np.where((near==1)&(top>1e-10),x.argmax(-1),-1).astype("i1")


def projected(indices,flags,gate):
    allow=np.isin(indices,ALLOWED)
    if gate:
        allow &= flags[np.arange(len(indices)),indices]
    return np.where(allow,indices,-1).astype("i1")


class Panel:
    def __init__(self,name,entries):
        self.name=name
        self.n=len(entries)
        self.gold=np.array([k for s,k in entries],dtype="i1")
        self.y=np.where(np.isin(self.gold,ALLOWED),self.gold,-1)
        self.support=self.y>=0
        self.oos=self.gold==-2
        self.axis=np.zeros(self.n,dtype="i1")
        self.s=np.zeros((2,self.n,7))
        self.flags=np.zeros((self.n,7),bool)
        self.keys=[]
        records=[]
        by_length=defaultdict(list)
        for i,(text,_) in enumerate(entries):
            x=drive(text,MODEL) if tokenize(text) else np.empty((0,7))
            records.append(x)
            flags=scope(text)
            for task in SELECTED:
                obj,act,no=flags[task]
                self.flags[i,TASKS.index(task)]=obj and act and not no
            self.keys.append((x.astype("u1").tobytes(),
                              tuple(v for name in SELECTED for v in flags[name])))
            if len(x):
                by_length[len(x)].append(i)
                a,b=(int(x[:,j].max()>=CUT) for j in (RESERVE,SCREEN))
                self.axis[i]=(a+2*b) if (a!=b) else 0
        for key,ids in sorted(by_length.items()):
            for start in range(0,len(ids),256):
                part=ids[start:start+256]
                self.s[:,part,:]=batch(np.stack([records[i] for i in part]))
        check(np.isfinite(self.s).all() and np.all(self.s[:,:,WORK]>=0))
        self.ids=[]
        self.actions={}
        for k,arm in enumerate(ARMS):
            all_levels=[]
            for t in range(9):
                u=self.s[k].copy()
                u[:,WORK]-=(t/8.)*u[:,WORK]*(self.axis!=0)
                all_levels.append(classify(u))
            levels=np.stack(all_levels)
            self.ids.append(levels)
            for j,g in enumerate(GATES):
                pred=np.stack([projected(p,self.flags,j) for p in levels])
                initial,final=pred[0],pred[-1]
                changed=pred!=initial
                check(np.all((~changed)|((initial==-1)&(pred==final)&(final>=0))))
                check(not np.any(changed[:-1]&~changed[1:]))
                self.actions[arm,g]=pred
        self.matched=self.verify()
        hits=calls=0
        delta=0.
        compare=(self.ids[0][0]!=self.ids[0][-1])|(self.ids[1][0]!=self.ids[1][-1])
        for i,x in enumerate(records):
            if not len(x) or (i>=32 and not compare[i]):
                continue
            for k,arm in enumerate(("hia48","no_theta")):
                native,n=state_scores(x,MODEL,arm)
                calls+=n
                delta=max(delta,float(np.max(abs(self.s[k,i]-native))))
                check(select(native)==int(classify(self.s[k,i])))
            hits+=1
        self.native=dict(rows=hits,hia_calls=calls,max_abs_score_gap=delta)
        check(delta==0.)
        self.native["full_changed_either_arm"]=int(compare.sum())

    def verify(self):
        matches={}
        if self.name!=PANELS[2]:
            file="DEVELOPMENT.json" if self.name==PANELS[0] else "RESULTS.json"
            old=json.loads((ROOT/"intent_field"/file).read_bytes())["stats"]["outcomes"]["hia48"]
            for i,child in enumerate(CHILDREN):
                raw=np.where((self.axis&i)!=0,self.ids[0][-1],self.ids[0][0])
                h=sha256(raw.astype("i1").tobytes()).hexdigest()
                check(h==old[child]["prediction_digest"])
                matches[child]=h
        else:
            old=json.loads((ROOT/"cross_intent/RESULTS.json").read_bytes())["results"]
            for g,key in zip(GATES,("hia48","hia48_gate")):
                names=[TASKS[i] if i>=0 else None for i in self.actions[ARMS[0],g][-1]]
                h=sha256(json.dumps(names,separators=(",",":")).encode()).hexdigest()
                check(h==old[key]["digest"])
                matches[key]=h
        return matches


def load_all(valid,large,cross):
    check(CUT==12 and np.count_nonzero(W[3]-W[0])==2)
    check(W[3,WORK,7]==W[3,WORK,8]==-1 and len(ALLOWED)==4)
    return [Panel(k,v) for k,v in rows(valid,large,cross).items()]
