"""Direct local binding of a tone channel to a perceived icon, Q38 integer HIA.
No UI, file, transcript, user label or process handle enters the readout.
"""
from hashlib import sha256
import json
import hia_q38 as h
import pixel_cycle as vision
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/"results"/"tone"))
import tone_stem as tones

N=7
ZERO=(0,)*20
BLANK=((0,)*5,)*20


def require(v,name):
    if not v:
        raise ValueError(name)


def pin(w):
    return sha256(json.dumps(w,separators=(',',':')).encode()).hexdigest()


def projection(e,w,key):
    require(type(key)==int and 0<=key<N,"tone")
    y,r=e.step(tuple(h.Q*int(i==key) for i in range(32)),w,ZERO)
    require(not any(r) and not any(y[N:]) and all(x in (0,h.Q) for x in y) and sum(y)<=h.Q,"key")
    return y.index(h.Q)+1 if any(y) else 0


def compile_rows(table):
    require(all(type(k)==type(v)==int and 0<=k<N and 1<=v<=N for k,v in table.items()),"domain")
    require(len(table)==len(set(table.values())),"conflict")
    rows=list(BLANK)
    for k,v in table.items():
        rows[v-1]=(k,k,h.S,0,0)
    return tuple(rows)


def write(e,w,key,icon):
    table={k:s for k in range(N) if (s:=projection(e,w,k))}
    require(w==compile_rows(table),"noncanonical")
    if key in table:
        require(table[key]==icon,"conflicting value")
        return w
    new=compile_rows({**table,key:icon})
    require(sum(a!=b for a,b in zip(new,w))==1,"row locality")
    for i in range(N):
        require(projection(e,new,i)==(icon if i==key else table.get(i,0)),"readback")
    return new


def close(e,w):
    visible=tuple(projection(e,w,k) for k in range(N))
    require(visible.count(0)==1,"one missing key")
    left=set(range(1,N+1))-set(visible)
    require(len(left)==1,"one missing icon")
    return write(e,w,visible.index(0),left.pop())


def observe(e,bank,w,wav,pixels):
    view=tones.analyze(wav,bank,e)
    require(view['accepted'] and len(view['events'])==1,"single note")
    icon,_=vision.scan(e,pixels)
    require(icon in range(1,N+1),"single highlight")
    return write(e,w,view['events'][0][0],icon)


def plan(e,bank,w,wav,pixels):
    signal=tones.analyze(wav,bank,e)
    if not signal["accepted"]:
        return None
    packet=signal['packet_q24']
    return resume(e,w,packet,pixels)


def resume(e,w,packet,pixels):
    sequence=tones.unpack(packet)
    if len(sequence)!=3 or any(k>=N for k,_ in sequence):
        return None
    which,xy=vision.scan(e,pixels,True)
    if which not in (1,2,3) or len(xy)!=N:
        return None
    # A dedicated HIA readout selects one of three events using the visual cue.
    keys=tuple(k+1 for k,_ in sequence)
    selector=((which-1,which-1,h.S,0,0),)+BLANK[1:]
    values,rem=e.step(keys+(0,)*29,selector,ZERO)
    require(not any(rem) and 1<=values[0]<=N,"selection")
    face=projection(e,w,values[0]-1)
    if not face:
        return None
    return face,xy[face],packet
