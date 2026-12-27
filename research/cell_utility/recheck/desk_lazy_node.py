"""Local desk client with optional evidence for the current observation only."""
from pathlib import Path
import socket
import struct
import sys
import time
from hashlib import sha256

if __package__:
    from .desk_node import MSG,deliver,take,decide,merge,check
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from desk_node import MSG,deliver,take,decide,merge,check


def accept(state,x,extra):
    if not extra:
        return
    check(len(extra)==1)
    confirmed,fail = divmod(extra[0],32)
    check(confirmed<6 and fail<31 and extra[0]!=0)
    pairs = [(x,a) for a in range(5) if (fail>>a)&1]
    if confirmed:
        pairs.append((x,confirmed+4))
    merge(state,pairs)


def peer(s):
    b = take(s)
    marker,me,mode,n = b[:4]
    check(marker==65 and me<8 and mode in (3,4) and n in (1,5) and len(b)==4+60*n and max(b[4:])<=4)
    scores = [b[j:j+n] for j in range(4,len(b),n)]
    state = [0]*60
    deliver(s,b"OK")
    for t in range(577):
        b = take(s)
        op,u,x = MSG.unpack(b[:4])
        check((u,op)==(t,b"Z" if t==576 else b"S"))
        extra = b[4:]
        if t==576:
            check(not extra)
            check(x==255)
            stamp = sha256(struct.pack("<60H",*state)).digest()
            deliver(s,stamp+struct.pack("<Q",time.process_time_ns()))
            return
        seen = set()
        own = set()
        for j in range(5):
            check(x<60)
            accept(state,x,extra)
            a = decide(scores[x],state[x],seen)
            deliver(s,MSG.pack(b"A",t,a))
            b = take(s)
            r,v,y = MSG.unpack(b[:4])
            extra = b[4:]
            check(y<60 or not extra)
            check((r,v)==(b"R",t) and (y<60 or y in (254,255)))
            ok = y!=254
            check(not ok or (y==255)==(a==4))
            k = a+5*int(ok)
            if not state[x]>>k&1:
                own.add((x,k))
            if y>=254:
                break
            seen.add(a)
            x = y
        else:
            raise ValueError("unterminated")
        merge(state,own)


if __name__=="__main__":
    with socket.socket(fileno=int(sys.argv[1])) as conn:
        conn.settimeout(15)
        peer(conn)
