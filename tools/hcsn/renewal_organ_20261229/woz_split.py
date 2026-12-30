"""44-byte typed state for the *synchronized* seven arms.

No counts, previous message, version or integrity tag are hidden in the bound.
Continuing a real session requires external binding of that envelope.
"""
from math import prod
from hashlib import sha256
import woz_cell as c
import woz_checkpoint_bound as b
import woz_pin as gate

need=c.need
S=c.h.S
Q=c.h.Q
K=("latch","system","uncoupled","coupled","explicit","echo")
SHARED=(2,5)
ECHO=tuple(i for i in range(8) if i not in SHARED)
STATES=tuple((i,j) for i in (None,0,1,2) for j in (None,0,1,2) if i is None or j is not None)
SLOTS=tuple(tuple(range(1+len(c.TABLE[i]))) if i!=7 else tuple(range(11))+(15,) for i in range(8))
# Train people are indices 1..10 or 15. The 0 label in the ontology has
# no encoding in the frozen TABLE. Zero here means the field is absent.
FULL=prod(map(len,SLOTS))
LIMIT=b.RADIX**3*len(STATES)*8*FULL**5*prod(len(SLOTS[k]) for k in ECHO)
BITS=(LIMIT-1).bit_length()
WIDTH=(BITS+7)//8
DOMAINS=((0,1,2),(3,4,5),(6,7))

def fresh(engine):
    return c.Circuit(engine),gate.paired(engine)

def turn(pair,line,previous):
    a,p=pair
    results=a.turn(line,previous)
    side=p.turn(line,previous)
    need(all(results[k]==side[k] for k in c.ARMS if k!='coupled'),"synchronization")
    results['explicit']=side['coupled']
    return results

def triples(pair):
    a,p=pair
    need((a.owner,a.context)==(p.owner,p.context),"owner")
    need(all(a.fields[k]==p.fields[k] for k in c.ARMS if k!='coupled'),"unsynced slots")
    left,right=a.clock['uncoupled'],a.clock['coupled']
    for x,y in ((left,p.clock['uncoupled']),(right,p.clock['coupled'].inner)):
        need(x.value==y.value and x.residual==y.residual,"unsynced clock")
        need(all(v% (S//2 if j<3 else S//4)==0 for j,v in enumerate(x.residual[:6]))
             and not any(x.residual[6:]),"carry")
    need(left.value[:3]==right.value[:3] and left.residual[:3]==right.residual[:3],"unequal fast")
    return tuple((left.value[j]*2+left.residual[j]//(S//2),
                  left.value[3+j]*4+left.residual[3+j]//(S//4),
                  right.value[3+j]*4+right.residual[3+j]//(S//4)) for j in range(3))


def pack(pair):
    a,p=pair
    value=b.encode_clock(triples(pair))
    value=value*len(STATES)+STATES.index((a.owner,a.context))
    slots={**a.fields,"explicit":p.fields["coupled"]}
    mask=0
    for j,n in enumerate(slots['reset']):
        if n:
            need(a.owner is not None and j in DOMAINS[a.owner] and n==slots['latch'][j],"reset subset")
            mask|=1<<(j%3)
    need(all(slots['echo'][j]==slots['latch'][j] for j in SHARED),"echo shared")
    value=value*8+mask
    for name in K:
        for j in (ECHO if name=="echo" else range(8)):
            value=value*len(SLOTS[j])+SLOTS[j].index(slots[name][j])
    need(value<LIMIT,"domain")
    return value.to_bytes(WIDTH,"big")


def unpack(engine,raw,overrides=0):
    need(type(raw)==bytes and len(raw)==WIDTH and type(overrides)==int and overrides>=0,"entry")
    n=int.from_bytes(raw,'big')
    need(n<LIMIT,"padding")
    slots={}
    for name in reversed(K):
        row=[0]*8
        for j in reversed(ECHO if name=="echo" else range(8)):
            n,x=divmod(n,len(SLOTS[j]))
            row[j]=SLOTS[j][x]
        slots[name]=row
    for j in SHARED:
        slots['echo'][j]=slots['latch'][j]
    n,mask=divmod(n,8)
    n,o=divmod(n,len(STATES))
    owner,context=STATES[o]
    row=[0]*8
    for i in range(3):
        if mask&(1<<i):
            need(owner is not None and i<len(DOMAINS[owner]),"mask")
            k=DOMAINS[owner][i]
            row[k]=slots['latch'][k]
            need(row[k]>0,"missing value")
    slots["reset"]=row
    clocks=b.decode_clock(n)
    pair=fresh(engine)
    for side,agent in enumerate(pair):
        agent.owner=owner
        agent.context=context
        agent.fields={name:tuple(slots[name if not side or name!='coupled' else "explicit"]) for name in c.ARMS}
        for j,label in enumerate(("uncoupled","coupled"),1):
            z=agent.clock[label]
            if isinstance(z,gate.Explicit):
                z.overrides=overrides
                z=z.inner
            z.value=tuple(x[0]//2 for x in clocks)+tuple(x[j]//4 for x in clocks)
            z.residual=tuple(x[0]%2*(S//2) for x in clocks)+tuple(x[j]%4*(S//4) for x in clocks)+(0,)*14
    need(pack(pair)==raw,"noncanonical")
    return pair


def split(pair,cold=False):
    a,p=pair
    return fresh(a.e) if cold else unpack(a.e,pack(pair),p.clock['coupled'].overrides)
