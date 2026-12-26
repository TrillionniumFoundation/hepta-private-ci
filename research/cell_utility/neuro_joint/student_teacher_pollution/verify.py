"""Verify the published contamination witnesses with scalar integer dot products only."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import zlib

HERE=Path(__file__).parent
S=1<<112
D=10**10
K=535
W=571
KEYS=20825
DEN=(1728<<48)**48
E=Q(48*3*33,2<<48)
GRID=10**12


def check(ok):
    if not ok:
        raise ValueError("contamination certificate mismatch")


def read_laws(raw,steps):
    posted=json.loads((HERE/"../student_teacher_decide/laws.json").read_bytes())
    check(posted["mass"]==sha256(raw).hexdigest() and Q(posted["variation"])==E)
    check(len(raw)==4*KEYS*360 and len(steps)==KEYS)
    rows=[]
    for start in (2,3):
        row=[0]*(4*K+1)
        for j,index in enumerate(steps):
            pos=(start*KEYS+j)*360
            row[index+2*K]+=int.from_bytes(raw[pos:pos+360],"little")
        check(sum(row)==DEN)
        rows.append([v*S//DEN for v in row])
    return rows


def digits(record,width,n):
    raw=zlib.decompress(bytes.fromhex(record["packed"]))
    value=int.from_bytes(raw,"little")
    check(len(raw)==(width*n+7)//8 and value.bit_length()<=width*n)
    bits=bytes((byte>>j)&1 for byte in raw for j in range(8))[:width*n]
    check(record["length"]==len(bits) and record["ones"]==sum(bits))
    check(sha256(bits).hexdigest()==record["digest"])
    return bits


def columns(law,size,duration):
    # Group all jumps outside the allowed interval. The high tail resets or opens at once.
    result=[]
    for index in range(size):
        low,high=(index-size+1,index) if duration else (-index,size-1-index)
        current=[]
        excess=0
        for j,v in enumerate(law):
            move=j-2*K
            if move>high:
                excess+=v
            elif v and move>=low:
                current.append((index-move if duration else index+move,v))
        result.append((excess,current))
    return result


def value(kernel,previous,top):
    high,inner=kernel
    total=high*top
    for pos,amount in inner:
        total+=previous[pos]*amount
    return total//S


def run(policy,first,second,record,duration):
    q=record["q"]
    check(type(q) is int and 0<=q<=D)
    n,width=(63,W) if duration else (16,2*K+1)
    witness=digits(record,width,n)
    old=[0]*width if duration else [int(x==2)*S for x in policy[16*width:]]
    for h in range(n):
        peak=old[0] if duration else S
        nxt=[]
        for j in range(width):
            action=1 if duration else policy[(15-h)*width+j]
            selected=witness[h*width+j]
            if action==1:
                u=value(first[j],old,peak)
                v=value(second[j],old,peak)
                check(selected==int(v>u) and max(u,v)<=peak)
                val=(q*peak+(D-q)*(v if selected else u))//D
                nxt.append(val+S if duration else val)
            else:
                check(action in (0,2) and selected==0)
                nxt.append(int(action==2)*S)
        old=nxt
        if duration:
            check(all(x>=y for x,y in zip(nxt,nxt[1:])))
    return old[0 if duration else K]


def certificate(policy,laws,data,duration):
    n,width=(63,W) if duration else (16,2*K+1)
    limit=8 if duration else Q(1,20)
    check(Q(data["limit"])==limit)
    lost=S-min(map(sum,laws))
    errors=0
    for h in range(n):
        errors+=(h if duration else 1)*lost+2
    max_steps=n if duration else 1
    corrections=E*n*max_steps
    first,second=[columns(row,width,duration) for row in laws]
    report=[]
    for label in ("pass","violation"):
        row=data["bracket"][label]
        floor=run(policy,first,second,row,duration)
        check(floor==row["floor"])
        lo=max(Q(0),Q(floor,S)-corrections)
        hi=min(Q(max_steps),Q(floor+errors,S)+corrections)
        check(row["bounds"]==[int(lo*GRID),-((-hi*GRID)//1)])
        check((hi<=limit) if label=="pass" else (lo>limit))
        report.append(row["q"])
    check(0<=report[0]<report[1]<=D and data["unresolved"]==report[1]-report[0]-1)
    return report


def verify(raw,old,body):
    record=json.loads((HERE/"results.json").read_bytes())
    check(record["scale"]==GRID and record["denominator"]==D)
    check(all(sha256((HERE/p).read_bytes()).hexdigest()==v for p,v in record["files"].items()))
    final={}
    for name,directory,packet in (("old","admit",old),("selected","duo",body)):
        posted=json.loads((HERE/f"../student_teacher_{directory}/selection.json").read_bytes())
        check(posted["packet"]["digest"]==sha256(packet).hexdigest())
        data=record["results"][name]
        moves=list(struct.unpack_from("<"+"h"*KEYS,packet))
        check(max(moves)==2*K and min(moves)>=-2*K and moves[data["trigger"]]==2*K)
        policy=packet[2*KEYS:]
        check(policy[K]==1 and len(policy)==17*(2*K+1))
        laws=read_laws(raw,moves)
        check(data["loss"]==S-min(map(sum,laws)))
        final[name]={}
        for mode in ("risk","duration"):
            final[name][mode]=certificate(policy,laws,data["models"][mode],mode=="duration")
            print(name,mode,final[name][mode],file=sys.stderr,flush=True)
        combo=data["combined"]
        check(combo["pass"]==min(v[0] for v in final[name].values()))
        check(combo["violation"]==min(v[1] for v in final[name].values()))
    return dict(denominator=D,witnesses=8,verified=final)


if __name__=="__main__":
    print(json.dumps(verify(*(Path(p).read_bytes() for p in sys.argv[1:4])),sort_keys=True))
