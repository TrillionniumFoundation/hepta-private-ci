"""Remove only veto coordinates that can damage already accepted parent outputs."""
import sys,json
from pathlib import Path
from collections import Counter
from copy import deepcopy
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'finite_feedback'),str(ROOT)]
from propose import source,fields,OBJECT,digest,load,Native,demand,compile_program,encode,tokens,choose,ExactStream
from partial import panel

POLICIES={'protect':0,'seen':1,'twice':2}

def addresses(parent):
    delta={}
    for group in ('home','commerce'):
        for addr,v in fields()[group].items():
            old=parent['lex']['en'].get(addr,[0]*7)
            demand(v==[0]*6+[16])
            if old[-1]<16:
                delta[addr]=v
    return delta

def active(keys,s):
    ts=tokens(s)
    return {w for i in range(len(ts)) for j in range(i+1,min(i+11,len(ts)+1))
            if (w:=' '.join(ts[i:j])) in keys}

def join(parent,patch,native):
    w=deepcopy(parent)
    out=w['lex']['en']
    undo={}
    for k,r in sorted(patch.items()):
        undo[k]=out.get(k)
        out[k]=[native.join(x,y) for x,y in zip(out.get(k,[0]*7),r,strict=True)]
    return w,undo

def restore(w,undo):
    p=deepcopy(w)
    for k,v in undo.items():
        if v is None:
            del p['lex']['en'][k]
        else:
            p['lex']['en'][k]=v
    return p

def repair(folder):
    first=load()
    keys=addresses(first)
    native=Native()
    lock,z=panel(folder,'train')
    chosen=json.loads((ROOT/'finite_feedback/PARTIAL.json').read_bytes())['stages'][-1]
    m=chosen['options']['minimum']
    demand(m==48 and chosen['reviewed']==234)
    raw=compile_program(first,fields(),m,native)
    demand(lock['candidates'][m]==digest(raw))
    rows=source(folder,'train')
    gains,losses=Counter(),Counter()
    labels=[]
    for i in lock['order'][:chosen['reviewed']]:
        if z[0,i]==z[m,i]:
            continue
        s,t=rows[i]
        a=active(keys,s)
        demand(a and z[0,i]>=0 and z[m,i]==-1)
        status=1 if OBJECT.get(t,-1)<0 else -int(OBJECT[t]==z[0,i])
        if status>0:
            gains.update(a)
        if status<0:
            losses.update(a)
        labels.append((a,status))
    demand((len(labels),sum(t==1 for a,t in labels),sum(t<0 for a,t in labels))==(32,28,4))
    variants={}
    for name,n in POLICIES.items():
        edits={k:v for k,v in keys.items() if not losses[k] and gains[k]>=n}
        w,inverse=join(first,edits,native)
        demand(restore(w,inverse)==first)
        lost=sum(t<0 and bool(edits.keys()&a) for a,t in labels)
        saved=sum(t>0 and bool(edits.keys()&a) for a,t in labels)
        demand(lost==0)
        if n==0:
            for k in keys.keys()-edits.keys():
                demand(any(k in a and t<0 for a,t in labels))
        variants[name]=dict(program=digest(w),write=edits,undo=inverse,
                            on_feedback=dict(gains=saved,losses=lost))
    return dict(parent=digest(first),veto48=digest(raw),effective_addresses=len(keys),
        feedback=chosen['evidence_digest'],drops=sorted(losses),variants=variants,
        authority='DENY_ALL',executed=False,joins=native.calls['join'])

if __name__=='__main__':
    print(json.dumps(repair(sys.argv[1]),sort_keys=True,indent=1))
