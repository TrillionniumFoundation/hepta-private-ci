"""Fixed stress environments. All prices and clocks are synthetic integer quantities.
No policy imports. No actual randomization bits are visible to an environment.
"""
from hashlib import sha256
from random import Random
from itertools import permutations
import json
DOMAINS=('icons','level')
FAMILIES=('runs','fake_edge','rare','alternating','load','tight','mimic','pulse')
N=192
K=12
P=tuple(permutations(range(7)))
GROUP=tuple(tuple(p for p in P if (sum(i!=v for i,v in enumerate(p))<=2)==y) for y in (0,1))


def raw(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def digest(x):return sha256(raw(x)).hexdigest()
def stream(domain,family,k,part):
    return Random(int.from_bytes(sha256(f'paid-6/{domain}/{family}/{k}/{part}'.encode()).digest(),'big'))


def labels(r,family):
    y=r.randrange(2)
    out=[]
    while len(out)<N:
        if family=='mimic':
            # Two isolated occurrences followed by a long extension, both symbols.
            w=r.randint(5,12)
            out.extend([y,1-y,y,1-y]+[y]*w+[1-y]*w)
            y^=1
        elif family=='pulse':
            out.extend([y]*r.choice((1,1,1,2,3,17)))
            y^=1
        elif family=='runs':
            out.extend([y]*r.randint(3,21))
            y^=1
        elif family=='fake_edge':
            d=r.randint(7,16)
            out.extend([1]*d+[0]*(2*d+r.randint(3,14)))
        elif family=='rare':out.append(int(r.randrange(10)==0))
        elif family=='alternating':
            y^=int(r.randrange(8)<7)
            out.append(y)
        else:
            if len(out)%37==0:rate=r.choice([1,3,5,7])
            out.append(int(r.randrange(8)<rate))
    return out[:N]


def schedules(domain,family,k):
    assert domain in DOMAINS and family in FAMILIES and 0<=k<K
    tasks=stream(domain,family,k,'children')
    price=stream(domain,family,k,'posted')
    noise=stream(domain,family,k,'private')
    actual=stream(domain,family,k,'observed')
    slack=stream(domain,family,k,'headroom')
    y=labels(stream(domain,family,k,'classes'),family)
    if domain=='icons':
        start=previous=tasks.choice(P)
        cap=[28,35]
    else:
        start=previous=tasks.randrange(128)
        cap=[15,19]
    rows=[]
    for t,local in enumerate(y):
        if domain=='icons':
            move=tasks.choice(GROUP[local])
            target=tuple(previous[i] for i in move)
        else:target=tasks.choice([i for i in range(128) if (abs(i-previous)<=1)==local])
        previous=target
        if t%23==0:busy=price.randrange(2)
        if t%11==0:drift=price.randrange(2)
        quotes=[]
        meters=[]
        for arm in (0,1):
            fee_hint=price.randint(108,128)
            time_hint=price.randint(104,132)
            if (family=='load' and arm==busy) or (family=='pulse' and arm==drift):
                fee_hint+=price.randint(80,214)
                time_hint+=price.randint(90,159)
            if family=='tight' and arm==busy:time_hint+=price.randint(60,134)
            spread=36 if family in ('load','tight','pulse') else 18
            quote=(fee_hint,fee_hint+spread,time_hint,time_hint+spread)
            quotes.append(quote)
            seq=[]
            for _ in range(cap[arm]):
                floor=0 if arm==drift else spread//2
                seq.append((fee_hint+floor+actual.randint(0,spread//2),
                            time_hint+floor+actual.randint(0,spread//2)))
            meters.append(seq)
        # Only the previous class, already certified by both policies, affects this quote.
        base=y[t-1] if t else 1
        exposed=[(cap[i]*(q[3]+1)+4) for i,q in enumerate(quotes)]
        horizon=max(exposed)
        if family in ('tight','pulse') and t%3:horizon=exposed[base]
        horizon+=slack.choice([0,1,32,128])
        errors=[noise.randrange(c+1) for c in cap]
        rows.append((quotes,horizon,target,errors,meters))
    return start,rows


def pins():
    out={}
    for d in DOMAINS:
        for f in FAMILIES:
            h=sha256()
            for k in range(K):h.update(raw(schedules(d,f,k))+b'\n')
            out[d+'_'+f]=h.hexdigest()
    return out


if __name__=='__main__':print(json.dumps(pins(),sort_keys=True,indent=1))
