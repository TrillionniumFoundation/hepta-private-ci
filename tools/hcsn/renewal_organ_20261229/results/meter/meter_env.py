"""Separate synthetic roots. The controller never imports this file or sees the PRNGs."""
from hashlib import sha256
from random import Random
import itertools,json

T=192
N=16
FAMILIES=('mimic','braid','relay','hook','stable','renew')
DOMAINS=('icons','level')
P=tuple(itertools.permutations(range(7)))
POOL=tuple(tuple(v for v in P if (sum(i!=a for i,a in enumerate(v))<=2)==k) for k in (0,1))

def code(o):return json.dumps(o,sort_keys=True,separators=(',',':')).encode()
def digest(o):return sha256(code(o)).hexdigest()
def rng(*key):
    h=sha256(code(['meter-7']+list(key))).digest()
    return Random(int.from_bytes(h,'big'))

def labels(f,r):
    b=r.randrange(2)
    out=[]
    while len(out)<T:
        if f=='mimic':
            w=r.randint(5,12)
            out.extend([b,1-b,b,1-b]+[b]*w+[1-b]*w)
            b^=1
        elif f=='braid':
            out.extend([b]*r.randint(4,14))
            for i in range(r.randint(2,9)):
                b^=1
                out.append(b)
        elif f=='hook':
            # Three identical truncated alternation lengths prime a switch then a shorter run.
            for k in (5,5,5,2,3):
                out.extend([b]*r.randint(4,7))
                for i in range(k):
                    b^=1
                    out.append(b)
        elif f=='relay':
            b^=int(r.randrange(16)<15)
            out.append(b)
        elif f=='stable':
            out.extend([b]*r.randint(3,21))
            b^=1
        elif f=='renew':
            for j in range(r.randint(19,37)):
                b^=int(r.randrange(2 if (len(out)//32)%2 else 8)==0)
                out.append(b)
        else:raise ValueError(f)
    return out[:T]

def cases(split,d,f,i):
    secret=rng(split,d,f,i,'secret')
    target=rng(split,d,f,i,'children')
    marks=rng(split,d,f,i,'errors')
    pattern=labels(f,secret)
    head=p=target.choice(P) if d=='icons' else target.randrange(128)
    cap=(28,35) if d=='icons' else (15,19)
    rows=[]
    for y in pattern:
        if d=='icons':
            p=tuple(p[j] for j in target.choice(POOL[y]))
        else:
            p=target.choice([v for v in range(128) if (abs(p-v)<=1)==y])
        rows.append((p,tuple(marks.randrange(a+1) for a in cap)))
    return head,rows

def timing_groups():
    for d in DOMAINS:
        for f in ('mimic','braid','hook','stable'):
            yield 'wire',d,f
    yield 'tone','icons','mimic'

def pins():
    pin={}
    for d in DOMAINS:
        for f in FAMILIES:
            pin['audit/'+d+'/'+f]=digest([cases('audit',d,f,i) for i in range(N)])
    for chan,d,f in timing_groups():
        pin[chan+'/'+d+'/'+f]=digest([cases(chan,d,f,i) for i in range(N)])
    return pin
if __name__=='__main__':print(json.dumps(pins(),indent=1,sort_keys=True))
