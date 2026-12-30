"""Offline revocation overlay. Imports no text source. It never calls a service."""
from hashlib import sha256
import json
import sqlite3
import woz_system_core as base

need=base.need
ZERO=bytes(8)
DOMAINS=((0,1,2),(3,4,5),(6,7))
GROUPS=((0,3,6),(1,4,7))
COPY=(0,1,3,4,6,7)
SCOPES=tuple(sum(1<<i for i in group) for group in DOMAINS)
CANCEL,ERASE,SWITCH,EXPIRE,REOPEN,UNSEAL=range(24,30)
MAX_SEQ=(1<<63)-1


def check_parts(raw,closed,roots):
    f,_=base.unpack(raw)
    need(type(closed) is int and 0<=closed<256 and len(roots)==6,'barrier width')
    need(all(not (closed>>i&1) or not v for i,v in enumerate(f)),'closed value')
    for k,m in zip(COPY,roots):
        need(type(m) is int and 0<=m<8 and bool(m)==bool(f[k]),'support width')
        blocked=sum((closed>>i&1)<<j for j,i in enumerate(GROUPS[k%3]))
        need(not m&blocked,'revoked source')


def pack(raw,closed,roots):
    check_parts(raw,closed,roots)
    n=(int.from_bytes(raw,'big')<<8)|closed
    for m in roots:
        n=n*8+m
    return n.to_bytes(8,'big')


def unpack(packet):
    need(type(packet) is bytes and len(packet)==8,'61-bit capsule')
    n=int.from_bytes(packet,'big')
    need(n<1<<61,'padding')
    roots=[]
    for _ in range(6):
        n,r=divmod(n,8)
        roots.append(r)
    n,closed=divmod(n,256)
    result=n.to_bytes(5,'big'),closed,tuple(reversed(roots))
    check_parts(*result)
    return result


def control(kind,index):
    need(type(kind) is int and type(index) is int,'control type')
    if kind in (CANCEL,EXPIRE,REOPEN):
        need(0<=index<3,'domain')
    elif kind in (ERASE,UNSEAL):
        need(0<=index<8,'field')
    else:
        need(kind==SWITCH and 0<=index<9 and index//3!=index%3,'switch')
    return bytes([kind])+index.to_bytes(4,'big')


def _build():
    # Fixed HIA gates. No weights, source addresses or layers depend on data.
    g=base._Builder()
    old=[g.source(w) for w in base.WIDTH]
    supports={k:g.source(3) for k in COPY}
    barrier=g.source(8)
    kill=g.source(8)
    release=g.source(8)
    fresh=dict(zip(COPY,g.source(6)))
    inherited=dict(zip(COPY,g.source(6)))
    n=len(g.depth)
    both=lambda *v:g.group(v,0)
    either=lambda *v:g.group(v,1)
    negate=lambda a:g.pair(0,a,1)[1]
    closed=[both(either(block,drop),negate(open_)) for block,drop,open_ in zip(barrier,kill,release)]
    keep=[negate(bit) for bit in closed]
    roots=[]
    filtered=[]
    for k,slot in enumerate(old):
        live=keep[k]
        if k in supports:
            u,v=[j for j in GROUPS[k%3] if j!=k]
            sources=[]
            hold=negate(either(fresh[k],inherited[k]))
            for j,origin in enumerate(GROUPS[k%3]):
                other=either(supports[u][j],supports[v][j])
                same=both(inherited[k],other)
                local=fresh[k] if origin==k else 0
                source=either(local,same,both(hold,supports[k][j]))
                sources.append(both(live,keep[origin],source))
            roots.extend(sources)
            live=either(*sources)
        filtered.extend(both(live,wire) for wire in slot)
    return n,len(g.depth),tuple(filtered+closed+roots),g.compile()


INPUTS,SIZE,OUTPUTS,PROGRAM=_build()
NET=sha256(json.dumps([INPUTS,SIZE,OUTPUTS,PROGRAM],separators=(',',':')).encode()).hexdigest()


def project(engine,fields,closed,roots,kill=0,release=0,fresh=0,inherit=0):
    need(not (kill&release or fresh&inherit),'contradictory edit')
    x=base._bits(fields,base.WIDTH)+base._bits(roots,(3,)*6)
    x+=base._bits((closed,kill,release,fresh,inherit),(8,8,8,6,6))
    need(len(x)==INPUTS-1,'wires')
    wires=[0]+x+[0]*(SIZE-INPUTS)
    for ptr,weights,initial,targets in PROGRAM:
        values=tuple(wires[i] for i in ptr)+(0,)*(32-len(ptr))
        y,rem=engine.step(values,weights,initial)
        for j,t in enumerate(targets):
            wires[t]=y[j]
            wires[t+1]=rem[j]>>37
    out=base._ints([wires[i] for i in OUTPUTS],base.WIDTH+(8,)+(3,)*6)
    return out[:8],out[8],out[9:]


def _lineage(old,current,domain,hint,event):
    # Host derives the reason for an existing base write, including same-value
    # writes which cannot be inferred by comparing old and new numbers.
    day,party,_,_,short,_,allowed,_,same_day,same_people=base._ints(
        base._event_bits(event),base.EVENT_WIDTH)
    if not allowed or not domain:
        return 0,0
    if short and (hint%6)//2==1:
        party=short
    fresh=inherit=0
    for j,k in enumerate(COPY):
        if k//3+1!=domain or not current[k]:
            continue
        direct=(day,party)[k%3]
        if direct:
            if direct==current[k]:
                fresh|=1<<j
        elif (same_day,same_people)[k%3]:
            donors={old[i] for i in GROUPS[k%3] if i!=k and old[i]}
            if donors=={current[k]}:
                inherit|=1<<j
    return fresh,inherit


def consume(engine,body,packet):
    """One already ordered record. Return updated state and a reason code.
    Call Journal.accept instead if duplicates, gaps or restarts are possible.
    """
    raw,closed,roots=unpack(body)
    fields,ctx=base.unpack(raw)
    need(type(packet) is bytes and len(packet)==5,'request width')
    code=packet[0]
    kill=release=fresh=inherit=0
    if code<24:
        event=packet[1:]
        candidate=base.advance(engine,raw,code,event)
        next_fields,ctx=base.unpack(candidate)
        fresh,inherit=_lineage(fields,next_fields,ctx,code,event)
        status='parent'
    else:
        index=int.from_bytes(packet[1:],'big')
        control(code,index)
        next_fields=fields
        if code==SWITCH:
            a,b=divmod(index,3)
            if ctx!=a+1:
                return body,'unbound_switch'
            kill=SCOPES[a]
            ctx=b+1
            status='switch'
        elif code in (CANCEL,EXPIRE):
            kill=SCOPES[index]
            status='cancel' if code==CANCEL else 'expired'
        elif code==ERASE:
            kill=1<<index
            status='erase'
        elif code==REOPEN:
            release=SCOPES[index]
            status='reopen'
        else:
            release=1<<index
            status='unseal'
    fields,closed,roots=project(engine,next_fields,closed,roots,kill,release,fresh,inherit)
    return pack(base.pack(fields,ctx),closed,roots),status


class Journal:
    """One trusted ordered lineage per dedicated SQLite DB, no messages logged.
    The persisted sequence high water and state are replaced in ONE transaction.
    No API accepts a remote replacement capsule. Not an authentication scheme.
    """
    def __init__(self,engine,connection):
        self.engine=engine
        self.db=connection
        need(not self.db.in_transaction,'dedicated idle connection')
        self.db.execute('CREATE TABLE IF NOT EXISTS offline_woz_state (id INTEGER PRIMARY KEY CHECK(id=1), seq INTEGER NOT NULL, body BLOB NOT NULL)')
        self.db.execute('INSERT OR IGNORE INTO offline_woz_state VALUES(1,0,?)',(ZERO,))
        self.db.commit()
        self.current()

    def current(self):
        seq,body=self.db.execute('SELECT seq,body FROM offline_woz_state WHERE id=1').fetchone()
        need(type(seq) is int and 0<=seq<=MAX_SEQ,'sequence')
        unpack(body)
        return seq,body

    def accept(self,seq,packet):
        need(type(seq) is int and 0<seq<=MAX_SEQ,'request number')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            prev,body=self.current()
            if seq!=prev+1:
                self.db.rollback()
                return 'old' if seq<=prev else 'gap'
            next_body,reason=consume(self.engine,body,packet)
            self.db.execute('UPDATE offline_woz_state SET seq=?,body=? WHERE id=1',(seq,next_body))
            self.db.commit()
            return reason
        except BaseException:
            self.db.rollback()
            raise
