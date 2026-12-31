"""Closed finite command calculus. The terminal executor sees only sixteen signal bits."""
from functools import lru_cache
from numbers import Integral
import numpy as np

WORDS=('','walk','look','run','jump','turn','left','right','opposite','around','twice','thrice','and','after')
LEX={s:i for i,s in enumerate(WORDS)if i}
ACTIONS=('','I_WALK','I_LOOK','I_RUN','I_JUMP','I_TURN_LEFT','I_TURN_RIGHT')
EOS=0
UNKNOWN=15
WIDTHS=(5,3,2,3,2,1)
N=512
K=sum(WIDTHS)
MAX_TICKS=10
MAX_ACTIONS=48


def encode(text):
    if not isinstance(text,str):raise TypeError('text')
    return tuple(LEX.get(token,UNKNOWN)for token in text.split())+(EOS,)


def signal(state,symbol=0,copies=0,repeat=1,boundary=0,ok=1):
    bits=[]
    for x,w in zip((state,symbol,copies,repeat,boundary,ok),WIDTHS):
        if not 0<=x<1<<w:raise ValueError('field')
        bits.extend((1 if x>>b&1 else -1)for b in range(w-1,-1,-1))
    return np.asarray(bits,dtype='<f4')


def weights():
    """All grammar, command identity and ordering choices are made at compilation time."""
    w=np.tile(signal(31,ok=0),(N,1))
    def put(s,e,*args,**kw):
        if w[s*16+e,-1]>0:raise ValueError('duplicate address')
        w[s*16+e]=signal(*args,**kw)
    for base in (0,8):
        for action in (1,2,3,4):put(base,action,base+1,action,1)
        put(base,5,base+2)
        for u in (1,2):
            put(base+u,8,base+3)
            put(base+u,9,base+4)
        for e,turn in ((6,5),(7,6)):
            for u in (1,2):put(base+u,e,base+5,turn,1)
            put(base+3,e,base+5,turn,2)
            put(base+4,e,base+5,turn,1,4)
        for u in (1,5):
            put(base+u,10,base+6,repeat=2)
            put(base+u,11,base+6,repeat=3)
        for u in (1,5,6):
            if base==0:
                put(u,12,8,boundary=1)
                put(u,13,8,boundary=2)
            put(base+u,EOS,30,boundary=3)
    return w


@lru_cache(maxsize=1)
def _default():
    a=weights();a.setflags(write=False)
    return a


def decode(row):
    a=np.asarray(row)
    if a.shape!=(K,)or a.dtype.kind not in 'fiu'or not np.all(np.isfinite(a))or np.any(a==0):return None
    word=0
    for pos in a>0:word=(word<<1)|int(pos)
    return ((word>>11)&31,(word>>8)&7,(word>>6)&3,(word>>3)&7,(word>>1)&3,word&1)


def dispatch(signals):
    """Bounded prefix/suffix and sequence buffer. No event, state or token access."""
    pre=post=frag=()
    done=False
    for z in signals:
        if done or z is None:return None
        _,v,count,mult,port,ok=z
        if not ok or v>6 or count>2 or (v==0)!=(count==0)or not 1<=mult<=4:return None
        if (len(frag)+count)*mult>24:return None
        frag=((v,)*count+frag)*mult
        if port in (1,2):
            if pre or post or not frag:return None
            if port==1:pre=frag
            else:post=frag
            frag=()
        elif port==3:
            if not frag:return None
            done=True
    if not done:return None
    return pre+frag+post


def decode_table(table):
    a=np.asarray(table)
    if a.shape!=(N,K):raise ValueError('controller array')
    return tuple(map(decode,a))


@lru_cache(maxsize=1)
def _decoded():
    return decode_table(_default())


def replay(events,port,trace=None):
    """port(address) returns already-decoded six fields. Numerical inference uses run()."""
    state=0
    ops=[]
    for i,event in enumerate(events):
        if i>=MAX_TICKS or type(event)is bool or not isinstance(event,Integral)or not 0<=event<16:return None
        addr=16*state+int(event)
        if trace is not None:trace.append(addr)
        row=port(addr)
        if row is None or not row[5]:return None
        ops.append(row)
        state=row[0]
    return dispatch(ops)


def run(events,table=None,*,trace=None):
    """Run unpadded, EOS-terminated events. table is (512,16) or a callable address -> 16 logits."""
    if callable(table):port=lambda i:decode(table(i))
    elif table is None:port=_decoded().__getitem__
    else:
        a=np.asarray(table)
        if a.shape!=(N,K):raise ValueError('controller array')
        port=lambda i:decode(a[i])
    return replay(events,port,trace)


def batch(rows,table=None):
    d=_decoded()if table is None else decode_table(table)
    return [replay(x,d.__getitem__)for x in rows]


def streams(rows,controller):
    """Synchronous active rows. controller(np.ndarray[B]) -> B x 16 logits."""
    events=[tuple(x)for x in rows]
    n=len(events)
    state=np.zeros(n,dtype='i8')
    alive=np.array([0<len(x)<=MAX_TICKS for x in events],dtype=bool)
    ops=[[]for _ in events]
    for j in range(MAX_TICKS):
        ids=np.array([i for i in np.flatnonzero(alive)if j<len(events[i])],dtype='i8')
        if not len(ids):break
        es=[events[i][j]for i in ids]
        if any(type(x)is bool or not isinstance(x,Integral)or not 0<=x<16 for x in es):raise ValueError('event')
        addr=state[ids]*16+np.asarray(es,dtype='i8')
        v=np.asarray(controller(addr))
        if v.shape!=(len(ids),K):raise ValueError('controller shape')
        for i,row in zip(ids,v):
            q=decode(row)
            if q is None or not q[5]:alive[i]=False
            else:state[i]=q[0];ops[i].append(q)
    return [dispatch(x)if alive[i] else None for i,x in enumerate(ops)]
