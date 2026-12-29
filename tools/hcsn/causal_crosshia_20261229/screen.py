"""Label-free duplicate audit. All opposite-repository keys are used for diagnostics only."""
from collections import Counter
from selection import ARMS,prior_records,masked,similarity,load,save,check


class Pattern:
    def __init__(self,keys):
        self.keys=bytes(keys)
        check(len(self.keys)>=8 and max(self.keys)<32,'key sequence')
        self.index=[0]*32
        for i,v in enumerate(self.keys):
            self.index[v]|=1<<i
        self.grams=Counter(self.keys[i:i+8] for i in range(len(keys)-7))
        self.hist=Counter(self.keys)


def overlap(a,b):
    return sum(min(n,b.get(v,0)) for v,n in a.items())


def bound(a,b,best):
    # Every monotone match is a common subsequence. A contiguous run of size
    # L>=8 also supplies at least L-7 shared windows, with multiplicities.
    if len(a.keys)>len(b.keys):
        a,b=b,a
    n,m=len(a.keys),len(b.keys)
    common=overlap(a.hist,b.hist)
    if common/n<best:
        return common/n
    span=min(common,7+overlap(a.grams,b.grams))
    if max(span/n,2*common/(n+m))<best:
        return max(span/n,2*common/(n+m))
    # Bit positions store increases along the current LCS row.
    bits=0
    for v in a.keys:
        x=b.index[v] | bits
        bits=x & ~(x-((bits<<1)|1))
    lcs=bits.bit_count()
    return max(min(span,lcs)/n,2*lcs/(n+m))


def closest(query,others):
    best=-1.
    winner=''
    checked=0
    rank=sorted(others,key=lambda k:len(query.grams.keys() & others[k].grams.keys()),reverse=True)
    for k in rank:
        sample=others[k]
        if bound(query,sample,best)<best:
            continue
        score=similarity(query.keys,sample.keys)
        checked+=1
        best,winner=max((best,winner),(score,k))
    return dict(score=best,closest=winner,exact_pairs=checked,total=len(others))


def audit(path):
    old={k:Pattern(v) for k,v in prior_records().items()}
    groups={}
    raw={}
    for name in ARMS:
        raw[name]=load(path/(name+'.json'))
        groups[name]={k:Pattern(masked(r)) for k,r in raw[name].items() if r and len(r)>=8}
    report={}
    for i,name in enumerate(ARMS):
        panel={}
        history=old.copy()
        for k,r in raw[name].items():
            if k not in groups[name]:
                panel[k]=dict(status='unsupported' if r is None else 'short',n=0 if r is None else len(r))
                continue
            x=groups[name][k]
            previous=closest(x,history)
            other=closest(x,groups[ARMS[1-i]])
            top=max(previous['score'],other['score'])
            panel[k]=dict(n=len(r),status='kept' if top<.80 else 'near',score=top,previous=previous,other=other)
            history[name+'/'+k]=x
        report[name]=panel
        print('screen',name,Counter(d['status'] for d in panel.values()),flush=True)
    save(path/'audit.json',report)
    return report
