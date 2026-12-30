"""Text-free state codec and fixed Q38 net for the system arm. Standard library only.
The caller supplies a checked HIA engine. A wire is one bit. No language model,
vocabulary loader, reference state, or service interface is used by this module.
"""
from hashlib import sha256
import json

S=1<<38
WIDTH=(3,4,11,3,4,4,3,4)
RADIX=(8,9,1441,8,9,9,8,12)
EVENT_WIDTH=(3,4,11,4,4,2,1,1,1,1)
R,H,T=8*9*1441,8*9*9,8*12
P=R*H*T
E=(R+H-1)*T
STABLE=3*P+1
READY=9*(P+E)+4
STREAM=27*(P+E)+22
EMPTY=bytes(5)
ZERO=(0,)*8


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def _code(raw,limit):
    need(type(raw) is bytes and len(raw)==5,'expected five bytes')
    n=int.from_bytes(raw,'big')
    need(n<limit,'out-of-range state')
    return n


def _rank(slots):
    need(len(slots)==8,'eight fields')
    p=0
    for i,(v,r) in enumerate(zip(slots,RADIX)):
        need(type(v) is int,'field type')
        if i==7:
            need(0<=v<=10 or v==15,'train count')
            v=11 if v==15 else v
        need(0<=v<r,'slot domain')
        p=p*r+v
    return p


def _unrank(p):
    need(0<=p<P,'field rank')
    f=[]
    for r in reversed(RADIX):
        p,v=divmod(p,r)
        f.append(v)
    if f[0]==11:
        f[0]=15
    return tuple(reversed(f))


def pack(slots,ctx):
    """35-bit committed state after a USER input. Domain code 0 is no context."""
    p=_rank(slots)
    need(type(ctx) is int and 0<=ctx<=3 and (ctx or not p),'context')
    return (0 if not ctx else 1+(ctx-1)*P+p).to_bytes(5,'big')


def unpack(raw):
    n=_code(raw,STABLE)
    if not n:
        return ZERO,0
    c,p=divmod(n-1,P)
    return _unrank(p),c+1


def _extra(p,day):
    # A day question changes the next transition only for a previously empty
    # restaurant or hotel field group. Pack the union without double counting.
    pair,t=divmod(p,T)
    r,hotel=divmod(pair,H)
    if day and not (r and hotel):
        return P+((hotel if not r else H-1+r)*T+t)
    return p


def _restore(z):
    if z<P:
        return z,0
    q,t=divmod(z-P,T)
    pair=q if q<H else (q-H+1)*H
    return pair*T+t,1


def _prompt(hint):
    need(type(hint) is int and 0<=hint<24,'prompt')
    domain,v=divmod(hint,6)
    return domain,v//2,v%2


def prepare(raw,hint):
    """35-bit committed state + 5-bit prompt -> 36-bit state ready for one USER."""
    fields,ctx=unpack(raw)
    last,ask,day=_prompt(hint)
    effective=last or ctx
    if effective:
        n=4+((effective-1)*3+ask)*(P+E)+_extra(_rank(fields),day)
    else:
        n=2*int(ask==2)+day
    return n.to_bytes(5,'big')


def unprepare(raw):
    """Return canonical fields, effective context, question type and day flag."""
    n=_code(raw,READY)
    if n<4:
        return ZERO,0,2*(n//2),n%2
    joint,z=divmod(n-4,P+E)
    p,day=_restore(z)
    return _unrank(p),joint//3+1,joint%3,day


def suspend(raw,hint):
    """38 bits. Supports overwriting pending SYSTEM input before the next USER."""
    slots,ctx=unpack(raw)
    last,ask,day=_prompt(hint)
    e=last or ctx
    if ctx:
        z=_extra(_rank(slots),day)
        n=22+((ctx-1)*9+(e-1)*3+ask)*(P+E)+z
    elif e:
        n=4+2*((e-1)*3+ask)+day
    else:
        n=2*int(ask==2)+day
    return n.to_bytes(5,'big')


def resume(raw):
    n=_code(raw,STREAM)
    if n<4:
        return EMPTY,4*(n//2)+n%2
    if n<22:
        return EMPTY,6+n-4
    joint,z=divmod(n-22,P+E)
    old,k=divmod(joint,9)
    p,day=_restore(z)
    return pack(_unrank(p),old+1),6*(k//3+1)+2*(k%3)+day


def _bits(values,widths):
    need(len(values)==len(widths),'word count')
    result=[]
    for n,w in zip(values,widths):
        need(type(n) is int and 0<=n<1<<w,'integer width')
        result.extend((n>>i)&1 for i in range(w))
    return result


def _ints(xs,widths):
    out=[]
    p=0
    for w in widths:
        out.append(sum(xs[p+i]<<i for i in range(w)))
        p+=w
    need(p==len(xs),'bit count')
    return tuple(out)


def event_bytes(values):
    b=_bits(values,EVENT_WIDTH)
    need(values[2]<=1440,'minute')
    return sum(v<<i for i,v in enumerate(b)).to_bytes(4,'big')


def _event_bits(raw):
    need(type(raw) is bytes and len(raw)==4,'four-byte user event')
    x=int.from_bytes(raw,'big')
    need(((x>>7)&2047)<=1440,'minute')
    return [(x>>i)&1 for i in range(32)]


class _Builder:
    """Build once, before a payload exists. No address generation at inference."""
    def __init__(self):
        self.depth=[0]
        self.memo={}
        self.nodes=[]

    def source(self,n):
        i=len(self.depth)
        self.depth.extend([0]*n)
        return tuple(range(i,i+n))

    def pair(self,a,b,carry=0):
        if b<a:
            a,b=b,a
        key=a,b,carry
        if key not in self.memo:
            i=len(self.depth)
            d=max(self.depth[a],self.depth[b])+1
            self.depth.extend([d,d])
            self.nodes.append((d,a,b,carry,i))
            self.memo[key]=(i,i+1)
        return self.memo[key]

    def group(self,items,carry):
        items=list(items)
        while len(items)>1:
            pairs=[self.pair(a,b,carry)[0] for a,b in zip(items[::2],items[1::2])]
            if len(items)%2:
                pairs.append(items[-1])
            items=pairs
        return items[0]

    def compile(self):
        out=[]
        for layer in range(1,max(self.depth)+1):
            nodes=[r for r in self.nodes if r[0]==layer]
            while nodes:
                inputs={}
                rows=[]
                add=[]
                destinations=[]
                while nodes and len(rows)<20:
                    _,a,b,c,k=nodes[0]
                    if len(set(inputs)|{a,b})>32:
                        break
                    nodes.pop(0)
                    i=inputs.setdefault(a,len(inputs))
                    j=inputs.setdefault(b,len(inputs))
                    rows.append((i,j,S//2,S//2,0))
                    add.append(c*(S//2))
                    destinations.append(k)
                out.append((tuple(inputs),tuple(rows)+((0,)*5,)*(20-len(rows)),
                            tuple(add)+(0,)*(20-len(add)),tuple(destinations)))
        return tuple(out)


def _design():
    g=_Builder()
    old=[g.source(w) for w in WIDTH]
    context=g.source(2)
    ask_count,ask_stay,day_q=g.source(3)
    day,party,clock,nights,short,main,allowed,book,same_day,same_people=[g.source(w) for w in EVENT_WIDTH]
    allowed,book,same_day,same_people=allowed[0],book[0],same_day[0],same_people[0]
    count=len(g.depth)
    both=lambda *args:g.group(args,0)
    anyof=lambda *args:g.group(args,1)
    flip=lambda bit:g.pair(0,bit,1)[1]
    xor=lambda a,b:g.pair(a,b)[1]
    mask=lambda bits,c:tuple(both(b,c) for b in bits)
    union=lambda a,b:tuple(anyof(i,j) for i,j in zip(a,b))
    choose=lambda a,b,t:union(mask(a,flip(t)),mask(b,t))
    # Short replies that match the full numeral grammar have no other direct
    # counts. The lexical adapter also excludes them from the count channels.
    party=union(party,mask(short,ask_count))
    nights=union(nights,mask(short,ask_stay))
    stay=anyof(*nights)
    # Domain 2 is hotel. An explicit main domain takes priority over nights.
    fallback=(both(context[0],flip(stay)),anyof(context[1],stay))
    ctx=choose(fallback,main,anyof(*main))
    own=(both(allowed,ctx[0],flip(ctx[1])),both(allowed,flip(ctx[0]),ctx[1]),
         both(allowed,ctx[0],ctx[1]))
    writing=anyof(book,anyof(*party),stay,day_q,same_day,same_people)
    # Only day writes can require the additional guard. Count, time and stay
    # already satisfy it on their own, as does an explicit same-field cue.
    day_ok=(anyof(writing,anyof(*clock),anyof(*(old[0]+old[1]+old[2]))),
            anyof(writing,anyof(*(old[3]+old[4]+old[5]))))
    def in_range(index,bits):
        if index in (1,4,5):
            return flip(both(bits[3],anyof(*bits[:3])))
        if index==7:
            # valid 0..10 or 15. Reject 11..14.
            return anyof(flip(both(bits[3],anyof(bits[2],both(*bits[:2])))),both(*bits))
        return None

    out=[]
    for k,x in enumerate((day,party,clock,day,party,nights,day,party)):
        v=anyof(*x)
        enable=own[k//3]
        if k in (0,3):
            enable=both(enable,day_ok[k//3])
        if k in (0,1,3,4,6,7):
            j=k%3
            a,b=[old[i] for i in (j,j+3,j+6) if i!=k]
            disagree=anyof(*(xor(l,r) for l,r in zip(a,b)))
            conflict=both(anyof(*a),anyof(*b),disagree)
            inherit=both(flip(v),flip(conflict),same_people if j else same_day)
            candidate=union(x,mask(union(a,b),inherit))
        else:
            candidate=x
        enabled=both(enable,anyof(*candidate))
        ok=in_range(k,candidate)
        if ok is not None:
            enabled=both(enabled,ok)
        out.extend(choose(old[k],candidate,enabled))
    return count,len(g.depth),tuple(out)+ctx,g.compile()


INPUTS,SIZE,OUTPUTS,PROGRAM=_design()
WEIGHT_SHA256=sha256(json.dumps([INPUTS,SIZE,OUTPUTS,PROGRAM],separators=(',',':')).encode()).hexdigest()


def run_bits(engine,inputs):
    """All arithmetic on event and payload bits uses the precompiled HIA net."""
    need(len(inputs)==INPUTS-1,'input wires')
    wires=[0]+list(inputs)+[0]*(SIZE-INPUTS)
    for sources,rows,carry,targets in PROGRAM:
        x=tuple(wires[i] for i in sources)+(0,)*(32-len(sources))
        y,r=engine.step(x,rows,carry)
        for i,dst in enumerate(targets):
            wires[dst]=y[i]
            wires[dst+1]=r[i]>>37
    return tuple(wires[i] for i in OUTPUTS)


def consume(engine,ready,event):
    """36-bit prepared snapshot and 32-bit event -> 35-bit committed snapshot."""
    old,effective,ask,day=unprepare(ready)
    x=_bits(old+(effective,),WIDTH+(2,))+[int(ask==1),int(ask==2),day]+_event_bits(event)
    y=run_bits(engine,x)
    row=_ints(y,WIDTH+(2,))
    return pack(row[:8],row[8])


def advance(engine,state,hint,event):
    return consume(engine,prepare(state,hint),event)
