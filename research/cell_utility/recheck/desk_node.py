"""Standalone desk participant. The only program argument is a connected local socket."""
from hashlib import sha256
import socket
import struct
import sys
import time

HEAD = struct.Struct("<4sIHHI")
MSG = struct.Struct("<cHB")
HUB = 65535


def check(ok):
    if not ok:
        raise ValueError("invalid desk stream")


def deliver(s,data):
    check(s.send(data)==len(data))


def take(s):
    b = s.recv(2048)
    check(0<len(b)<2048)
    return b


def encode(t,i,j,items):
    return HEAD.pack(b"DCK1",t,i,j,len(items))+bytes(v for p in sorted(items) for v in p)


def parse(data,t,i,j):
    check(len(data)>=16 and data[:16]==HEAD.pack(b"DCK1",t,i,j,(len(data)-16)//2))
    return facts(data[16:])


def facts(data):
    check(len(data)%2==0 and len(data)<=600)
    items = list(zip(data[::2],data[1::2]))
    check(sorted(set(items))==items and all(x<60 and a<10 for x,a in items))
    return set(items)


def merge(state,items):
    for x,k in items:
        q = state[x]|1<<k
        check((q>>5).bit_count()<=1 and not ((q>>5)&q) and (q&31)!=31)
        state[x] = q


def decide(scores,mask,seen):
    if mask>>5:
        a = mask.bit_length()-6
        check(a not in seen)
        return a
    pool = [j for j in range(5) if not mask>>j&1 and j not in seen]
    check(pool)
    return min(pool,key=lambda j:(-scores.count(j),scores.index(j) if j in scores else 5,j))


def peer(s):
    b = take(s)
    marker,me,mode,n = b[:4]
    check(marker==65 and me<8 and mode<3 and n in (1,5) and len(b)==4+60*n and max(b[4:])<=4)
    scores = [b[j:j+n] for j in range(4,len(b),n)]
    state = [0]*60
    deliver(s,b"OK")
    for t in range(577):
        b = take(s)
        op,u,x = MSG.unpack(b[:4])
        check((u,op)==(t,b"Z" if t==576 else b"S"))
        if len(b)>4:
            check(mode==2 and t>0)
            additions = facts(b[4:])
            check(not any(state[p]>>k&1 for p,k in additions))
            merge(state,additions)
        if t==576:
            check(x==255)
            stamp = sha256(struct.pack("<60H",*state)).digest()
            deliver(s,stamp+struct.pack("<Q",time.process_time_ns()))
            return
        seen = set()
        own = set()
        for j in range(5):
            check(x<60)
            a = decide(scores[x],state[x],seen)
            deliver(s,MSG.pack(b"A",t,a))
            r,v,y = MSG.unpack(take(s))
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
        if mode==1:
            deliver(s,encode(t,me,HUB,own))
            nxt = parse(take(s),t,HUB,me)
            check(not any(state[x]>>k&1 for x,k in nxt))
            merge(state,nxt)


if __name__=="__main__":
    with socket.socket(fileno=int(sys.argv[1])) as conn:
        conn.settimeout(15)
        peer(conn)
