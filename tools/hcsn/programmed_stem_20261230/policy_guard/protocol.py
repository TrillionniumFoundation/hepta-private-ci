"""Pinned chronology, source adapter and aggregate-only metric definitions."""
import csv,io
from decimal import Decimal, ROUND_HALF_UP
import numpy as np
from guard import *
def files():
    z={p:digest((ROOT/p).read_bytes()) for p in ('PLAN_ZH.md','SOURCE.json','guard.py','develop.py','protocol.py','evaluate.py')}
    z['../policy_teacher/MANIFEST.json']=digest((PARENT/'MANIFEST.json').read_bytes())
    return z
def locked():
    check()
    for n,h in read(PARENT/'MANIFEST.json').items():assert digest((PARENT/n).read_bytes())==h
    assert read(ROOT/'LOCK.json')==files()
def months(path):
    a=Path(path).read_bytes()
    source=read(ROOT/'SOURCE.json')
    r=[(int(z['Date'][:4])*12+int(z['Date'][5:7])-1,Decimal(z['Average'])) for z in csv.DictReader(io.StringIO(a.decode('utf-8-sig')))]
    assert r==sorted(r) and len(set(k for k,v in r))==len(r)
    out=[[],[],[]]
    for (k,x),(j,y) in zip(r,r[1:]):
        year=j//12
        if not 1958<=year<=2025 or j!=k+1 or min(x,y)<=0:continue
        w=int(((y-x)*4).to_integral_value(rounding=ROUND_HALF_UP))
        t=7+min(8,max(-7,w))
        out[0 if year<=1980 else 1 if year<=2002 else 2].append(t)
    assert all(out)
    return out,dict(sha256=digest(a),bytes=len(a),commit=source['commit'])
def shifted(sets):
    rng=np.random.Generator(np.random.PCG64(178411))
    for i,rows in enumerate(sets):
        out=[]
        for x in rows:
            slot=int(rng.integers(6))+1
            gate=int(rng.integers(8))
            if i==0:pos=0
            elif i==1:pos=1+(slot-1)%3 if gate<4 else 0
            else:pos=4+(slot-1)%3 if gate<(6 if x<7 else 2) else 0
            out.append((x,pos))
        yield out
def feature_fault(words,x,t):
    spent=False
    def ask(q):
        nonlocal spent
        lie=(not spent and q==t)
        spent=spent or lie
        return int((x<=q)^lie)
    z=run(words,ask)
    assert z['pred'] in (None,x)
    return z
def score(seq,baseline):
    out=dict(n=len(seq),certified=0,calls=0,gains=0,losses=0,slower=0,saved=0,saved_old=0,reordered=0,
             requests=[0]*6,cert_by_step=[0]*7)
    for z,p in zip(seq,baseline,strict=True):
        ok=z['pred'] is not None
        old=p['pred'] is not None
        x=p['calls']-z['calls']
        out['certified']+=int(ok)
        out['calls']+=z['calls']
        out['gains']+=int(ok and not old)
        out['losses']+=int(old and not ok)
        out['slower']+=int(x<0)
        out['saved']+=x
        out['saved_old']+=x*int(old and ok)
        out['reordered']+=int(any(u[0]!=v[0] for u,v in zip(z['path'],p['path'])))
        if ok:out['cert_by_step'][z['calls']]+=1
        for h in range(z['calls']):out['requests'][h]+=1
    assert out['certified']==sum(out['cert_by_step']) and out['calls']==sum(out['requests'])
    return out
def compare(data,policies):
    rows={k:table(words) for k,words in policies.items()}
    seq={k:[v[x+16*slot] for x,slot in data] for k,v in rows.items()}
    out={k:score(v,seq['old']) for k,v in seq.items()}
    for k in ('s1','s2','s3','s4','s5','best_compatible'):
        assert out[k]['losses']==out[k]['slower']==0
    return out
if __name__=='__main__':dump(ROOT/'LOCK.json',files())
