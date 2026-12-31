"""Sample counts and paired outcomes for frozen decision thresholds."""
import json
from math import comb
import numpy as np
from front import Front,decision,HERE,check,DIGITS
from split import split,subset,pin


def compact(a):
    return int(np.count_nonzero(a))


def top(hits):
    return np.array([int(h.name) if h.name in DIGITS else -1 for h in hits])


def gated(hits):
    return np.array([decision(h) for h in hits])


def tally(y,z):
    return [compact(y==z),compact((y!=z)&(z>=0)),compact(z<0)]


def summary(y,hits):
    a,b=top(hits),gated(hits)
    return dict(first=tally(y,a),gated=tally(y,b),
                by_class=[tally(y[y==k],b[y==k]) for k in range(10)],
                first_matrix=np.bincount(y*11+(a+11)%11,minlength=110).reshape(10,11).tolist())


def paired(y,a,b):
    def pair(f):
        left=f(a)==y
        right=f(b)==y
        l,r=compact(left&~right),compact(right&~left)
        n=l+r
        p=min(1.,2*sum(comb(n,j) for j in range(min(l,r)+1))/(1<<n))
        return [l,r,round(p,10)]
    return dict(first=pair(top),gated=pair(gated))


def collect(head,images):
    votes={}
    for start in range(0,len(images),64):
        row=head.predict(images[start:start+64])
        for name,hits in row.items():
            votes.setdefault(name,[]).extend(hits)
    return votes


def trial(tag):
    source=json.loads((HERE/'PIN.json').read_text())
    check(pin()==source['data'])
    head=Front()
    check(source['reader']==head.fingerprint())
    images,y=subset(tag)
    votes=collect(head,images)
    result=dict(split=tag,n=len(images),scores={k:summary(y,h) for k,h in votes.items()},
                linked={k:paired(y,votes[k],votes['direct']) for k in ('joint','panel')})
    return head,images,y,votes,result


def run():
    return trial('dev')[-1]
