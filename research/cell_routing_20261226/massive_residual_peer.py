"""One independent sender with only a public training shard and the locked action dictionary."""
from base64 import b64decode,b64encode
from hashlib import sha256
import json
from math import sqrt,fsum
from pathlib import Path
from struct import Struct
import sys
from time import perf_counter_ns as clock
import zlib

from collect_kernel import COUNT,Kernel,need
from massive_peer import META,assignment,body,public_rows,stamp

WORDS = "8f767f2c2f5721485e24ab8977df61ef9d7ad86f296bad7b47c4e42f595012cd"
SIZE = 64*60+60
PACK = Struct("<3840b60B")
STEP = 1024
LENGTH = META.size+PACK.size+32


def dot(x,y):
    return fsum(u*v for u,v in zip(x,y,strict=True))


def cholesky(x):
    out = []
    for i,a in enumerate(x):
        row = []
        for j in range(i):
            row.append((dot(a,x[j])-dot(row,out[j][:j]))/out[j][j])
        row.append(sqrt(dot(a,a)+64-dot(row,row)))
        out.append(row)
    return out


def triangular(l,rhs):
    y = []
    for i,z in enumerate(rhs):
        y.append((z-dot(l[i][:i],y))/l[i][i])
    for i in reversed(range(len(y))):
        y[i] = (y[i]-fsum(y[j]*l[j][i] for j in range(i+1,len(y))))/l[i][i]
    return y


def proposal(rows,names):
    public_rows(rows)
    need(len(rows)>0 and len(names)==60 and all(len(v)==63 and all(
         type(a) is int and -124<=a<=124 for a in v) and any(v) for v in names),"codes")
    x = [[c/31 for c in r]+[1.] for _,_,r,_ in rows]
    labels = [a for *_,a in rows]
    l = cholesky(x)
    cols = list(zip(*x,strict=True))
    out = []
    clipped = 0
    min_gap = .5
    extreme = 0.
    for j,h in enumerate(names):
        scale = 2*sqrt(dot(h,h))
        initial = [v/scale for v in h]+[0.]
        residual = [int(j==y)-dot(r,initial) for y,r in zip(labels,x,strict=True)]
        weight = triangular(l,residual)
        for col in cols:
            u = dot(col,weight)*STEP
            projected = round(u)
            min_gap = min(min_gap,.5-abs(projected-u))
            clipped+=int(abs(projected)>127)
            extreme = max(extreme,abs(u))
            out.append(max(-127,min(127,projected)))
    out.extend(labels.count(j) for j in range(60))
    return out,dict(clip=clipped,round_gap=min_gap,max_scaled=extreme)


def scope(station,names):
    rank,root,rows = assignment(station,"e")
    need(stamp(names)==WORDS,"prior")
    return rank,stamp(["menu_residual_v1",root,WORDS,STEP,64,2]),rows


def encode(rank,ref,count,values):
    need(len(values)==SIZE and count==sum(values[-60:]) and 0<count<=178 and
         min(values[:3840])>=-127 and max(values[:3840])<=127 and
         min(values[3840:])>=0 and max(values[3840:])<=178,"values")
    data = META.pack(b"HR01",rank,10,count,bytes.fromhex(ref))+PACK.pack(*values)
    return data+sha256(data).digest()


def verify(frame,rank,ref):
    need(type(frame) is bytes and len(frame)==LENGTH and rank in range(4),"shape")
    magic,sender,bits,n,scope_hash = META.unpack_from(frame)
    need(magic==b"HR01" and sender==rank and bits==10 and scope_hash.hex()==ref,"binding")
    values = list(PACK.unpack_from(frame,META.size))
    need(frame==encode(rank,ref,n,values),"bytes")
    return values


def offer(station,names):
    rank,ref,rows = scope(station,names)
    start = clock()
    values,info = proposal(rows,names)
    fit = clock()-start
    frame = encode(rank,ref,len(rows),values)
    packed = zlib.compress(frame,9)
    return dict(ref=ref,peer=rank,fit_ns=fit,info=info,size=[len(rows),len(frame),len(packed)],
                stamp=sha256(frame).hexdigest(),data=b64encode(frame).decode())


def abi(engine,left,right,sign):
    need(sign in (-1,1) and len(left)==len(right)==SIZE,"merge")
    out = []
    for i in range(0,SIZE,COUNT):
        x = left[i:i+COUNT]
        y = [sign*v for v in right[i:i+COUNT]]
        pad = [0]*(COUNT-len(x))
        chunk = engine.add(x+pad,y+pad)
        need(chunk[len(x):]==pad,"padding")
        out.extend(chunk[:len(x)])
    need(out==[u+sign*v for u,v in zip(left,right,strict=True)],"exact")
    return out


def check(station,names,packets,engine):
    rank,ref,rows = scope(station,names)
    need(len(packets)==4,"population")
    values = [verify(b64decode(data,validate=True),i,ref) for i,data in enumerate(packets)]
    need(values[rank]==proposal(rows,names)[0],"local fit")
    expected = [sum(v[j] for v in values) for j in range(SIZE)]
    hashes = {}
    operations = 0
    t = clock()
    for bits in range(1,16):
        if not bits&(1<<rank):
            continue
        other = [i for i in range(4) if i!=rank and bits&(1<<i)]
        u = values[rank]
        for i in other:
            u = abi(engine,u,values[i],1)
            operations+=1
        hashes[str(bits)] = stamp(u)
        full = u
        if bits==15:
            need(u==expected,"complete")
        for i in reversed(other):
            u = abi(engine,u,values[i],-1)
            operations+=1
        need(u==values[rank],"rollback")
        for i in reversed(other):
            u = abi(engine,u,values[i],1)
            operations+=1
        need(full==u,"restoration")
    elapsed = clock()-t
    need(operations==36 and (SIZE+COUNT-1)//COUNT==6,"accounting")
    return dict(ref=ref,peer=rank,states=hashes,calls=operations*6,elapsed_ns=elapsed)


if __name__=="__main__":
    home = Path(sys.argv[1])
    stage = sys.argv[2]
    station = json.loads((home/"local.json").read_bytes())["e"]
    names = json.loads((home/"residual_terms.json").read_bytes())
    need(stage in ("offer","check"),"mode")
    if stage=="offer":
        doc = offer(station,names)
    else:
        doc = check(station,names,json.loads((home/"deliver.json").read_bytes()),Kernel(home))
    with (home/(stage+".json")).open("xb") as out:
        out.write(body(doc)+b"\n")
