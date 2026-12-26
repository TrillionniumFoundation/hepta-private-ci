"""One-round relay for the same five synthetic collectors. No calls to external services."""
from base64 import b64encode,b64decode
from pathlib import Path
import json
import os
from struct import Struct
from ..peer import ALL,STOPS,CASES,M,act,confirm,replay,check

PAIR=Struct(">HH")
AUDIT=Struct(">HHHH")
USE=Struct(">bbHHH")
VERSION=1
WIDTH=len(CASES)


def encode(raw):
    return b64encode(raw).decode("ascii")


def decode(data):
    raw=b64decode(data,validate=True)
    check(encode(raw)==data)
    return raw


def body(rows,full):
    mask=0
    records=[]
    for j,row in enumerate(rows):
        if row is None:
            continue
        mask|=1<<j
        a,_,c,hits,success=row
        records.append(AUDIT.pack(a,c,hits,success) if full else PAIR.pack(a,c))
    return bytes([mask])+b"".join(records)


def unpack(raw,t,full):
    check(raw and 0<=t<len(STOPS))
    mask=raw[0]
    codec=AUDIT if full else PAIR
    check(mask<1<<WIDTH and len(raw)==1+mask.bit_count()*codec.size)
    it=iter(codec.iter_unpack(raw[1:]))
    rows=[]
    for j in range(WIDTH):
        if not (mask>>j)&1:
            rows.append(None)
            continue
        a,c,*extra=next(it)
        b=STOPS[t]-a-c
        check(b>=0)
        # Minimal feasible auxiliary fields. Never interpreted as actual peer outcomes.
        rows.append([a,b,c,*(extra if full else (c,0))])
    return rows


def state_bytes(state):
    digits=[v+1 for group in state for pair in group for v in pair]
    check(len(digits)==60 and all(0<=n<3 for n in digits))
    return sum(n*3**j for j,n in enumerate(digits)).to_bytes(12,"little")


def prefix(t,i):
    check(t in range(6) and i in ALL)
    return bytes([VERSION,t,i])


def request(t,i,previous=(),seed=None):
    out=prefix(t,i)
    if t in (0,5):
        check(len(bytes.fromhex(seed))==32 and not previous)
        return encode(out+bytes.fromhex(seed))
    check(len(previous)==M and seed is None)
    for owner,response in enumerate(previous):
        record=decode(response)
        check(record[:3]==prefix(t-1,owner))
        if owner!=i:
            rows=unpack(record[15:],t-1,True)
            out+=bytes([owner])+body(rows,False)
    return encode(out)


def merge(raw,t,i,seed,history,pending):
    check(1<=t<=4 and len(history)==t-1)
    check(raw[:3]==prefix(t,i))
    at=3
    packets=[]
    for k in ALL:
        if k==i:
            rows=unpack(decode(pending),t-1,True)
        else:
            check(len(raw)>=at+2 and raw[at]==k)
            at+=1
            end=at+1+PAIR.size*raw[at].bit_count()
            rows=unpack(raw[at:end],t-1,False)
            at=end
        packets.append([seed,t-1,k,rows])
    check(at==len(raw))
    return history+[packets]


def step(message,i,t,prior):
    raw=decode(message)
    check(raw[:3]==prefix(t,i))
    if t==0:
        check(prior is None and len(raw)==35)
        seed=raw[3:].hex()
        history=[]
    else:
        check(prior[:2]==[i,t])
        _,_,seed,history,pending=prior
        if t==5:
            check(len(raw)==35 and pending is None)
            d=(i+1)%M
            value=confirm(seed,history,d,raw[3:].hex(),i)
            return encode(raw[:3]+bytes([d])+b"".join(USE.pack(*row) for row in value["decisions"])),None
        history=merge(raw,t,i,seed,history,pending)
    result=act(seed,history,i)
    wire=prefix(t,i)+state_bytes(result["state"])
    if t==4:
        d=(i+1)%M
        history=[r[:d]+r[d+1:] for r in history]
        reduced,_=replay(seed,history,d)
        check(all(x[0]==y[d] for x,y in zip(reduced,result["state"],strict=True)))
        pending=None
    else:
        payload=body(result["packet"][3],True)
        pending=encode(payload)
        wire+=payload
    return encode(wire),[i,t+1,seed,history,pending]


def saved(value):
    return json.dumps(value,separators=(",",":")).encode()


def device(folder,i,t,message):
    root=Path(folder)
    check(root.is_absolute() and not root.is_symlink() and root.stat().st_uid==os.getuid()
          and not root.stat().st_mode&0o077)
    tag=root/"owner"
    check(tag.read_text()=="paired-v1-"+str(i))
    current=root/str(t)
    prior=json.loads(current.read_bytes()) if t else None
    reply,value=step(message,i,t,prior)
    if value is not None:
        with (root/str(t+1)).open("xb") as out:
            out.write(saved(value))
    if t:
        current.unlink()
    if t==5:
        tag.unlink()
        root.rmdir()
    return reply
