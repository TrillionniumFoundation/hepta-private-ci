"""Literal path verification, independent of the optimizer. Read-only, no compiler or source data needed."""
from native import ROOT,sha,ensure
from solver import read,GUARD
from teach import load
from collections import Counter
def literal(words,x,position=0,threshold=-1):
    i=1
    seen=set()
    record=[]
    while True:
        w=words[i]
        if w&16384:
            return ((w>>9)&15 if w&8192 else None),tuple(record)
        # If both failures happened the transcript can in principle exit the compile domain.
        if w==0 or len(record)>=6:return 'unsupported',tuple(record)
        q=(w>>(4*bool(w&256)))&15
        assert (q in seen)==bool(w&256) and q<15
        y=(x<=q)^(len(record)+1==position)^(q==threshold and q not in seen)
        seen.add(q)
        record.append((q,int(y)))
        i=2*i+int(y)
def one(words):
    out=[]
    for j in range(22):
        for x in range(16):
            y,path=literal(words,x,j if j<7 else 0,j-7)
            candidates={a for a in range(16) if sum((a<=q)!=v for q,v in path)<=1}
            assert x in candidates
            if y is not None:assert candidates=={x} and y==x
            out.append((y,len(path)))
    return out
def both(words):
    counts=Counter()
    first=None
    for x in range(16):
        for j in range(1,7):
            for t in range(15):
                y,p=literal(words,x,j,t)
                code='reject' if y==None else 'unsupported' if y=='unsupported' else 'correct' if y==x else 'wrong'
                counts[code]+=1
                if code=='wrong' and first is None:
                    first=dict(x=x,position=j,threshold=t,prediction=y,path=p)
    assert sum(counts.values())==1440
    return dict(summary=dict(counts),first_error=first)
def audit():
    r=read(ROOT/'RECORD.json')
    old=load(r['initial'])
    reports=r['reports']
    charged=0
    for k,z in reports.items():
        current=load(z['bank'])
        prev=z['restore']
        fee=sum((a^b).bit_count() for a,b in zip(current,prev,strict=True))
        assert fee==z['meta']['fee']==z['bank']['flips']
        charged+=fee
        subset=112 if k in ('s1','s2','s3','s4','s5','direct') else 352
        for (x,n),(y,m) in list(zip(one(prev),one(current),strict=True))[:subset]:
            assert n>=m and (x is None or x==y)
    checked={k:load(v['bank']) for k,v in reports.items() if k in ('direct','dual','bridge')}
    checked['old']=old
    measured={}
    for key,words in checked.items():
        rows=one(words)
        def measure(data):return [sum(x is not None for x,n in data),sum(n for x,n in data)]
        measured[key]=dict(clean=measure(rows[:16]),slot=measure(rows[:112]),
                           feature=measure(rows[112:]),all=measure(rows),two_errors=both(words))
    return dict(measured=measured,edits=len(reports),fee_including_counterfactuals=charged)
if __name__=='__main__':
    from protocol import dump
    v=audit()
    dump(ROOT/'AUDIT.json',v)
    print(v)
