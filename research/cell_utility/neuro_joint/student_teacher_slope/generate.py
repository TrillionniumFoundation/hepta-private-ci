"""Fixed-width slope options. Each uses the same seven charged pilot slots as the constant comparator."""
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_reserve import mass as old

m,h,check,G,t=old.m,old.h,old.check,old.G,old.t
HERE=Path(__file__).parent
K,N,A=old.K,old.N,old.HISTORY
INCREASE=(0,*range(-8,0),*range(1,8))
COUNT=len(INCREASE)*A
FILES=("PLAN.md","__init__.py","generate.py","test_generate.py",
       "../student_teacher_reserve/mass.py","../student_teacher_reserve/mass.json",
       "../student_teacher_reserve/selection.json","../student_teacher_reserve/verified.json",
       "../student_teacher_masks/history.json")


def sources():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def pack(theta,slope):
    check(type(theta)==type(slope)==int and -3*K<=theta<=K and -8<=slope<=7)
    return ((theta+3*K)|((slope&15)<<12)).to_bytes(2,"little")


def unpack(body):
    check(type(body)==bytes and len(body)==2)
    n=int.from_bytes(body,"little")
    y=n&4095
    check(y<A)
    return y-3*K,(n>>12)-(16 if n&32768 else 0)


def params(i):
    q,x=divmod(i,A)
    check(0<=q<len(INCREASE))
    return x-3*K,INCREASE[q]


def addresses():
    passed=0
    seen=set()
    for j in range(65536):
        candidate=j.to_bytes(2,"little")
        if (j&4095)>=A:
            try:
                unpack(candidate)
            except ValueError:
                continue
            raise ArithmeticError("unassigned field")
        theta,slope=unpack(candidate)
        check(pack(theta,slope)==candidate)
        passed+=1
        seen.add((theta,slope))
    check(passed==len(seen)==COUNT and all(params(i) in seen for i in range(COUNT)))
    return dict(accepted=passed,rejected=65536-passed)


def decomposition(calc,key):
    layers=[]
    previous=[0]*A
    for n in range(1,N+1):
        _,current,accepted=calc.path(key[:n])
        row=[x-y for x,y in zip(current,previous,strict=True)]
        check(min(row)>=0 and row[0]==0)
        layers.append(list(accumulate(row)))
        previous=current
    lost=old.S-sum(previous)-accepted
    check(len(layers)==N and 0<=lost<=N*calc.rounding)
    return layers,lost


def offsets(slope):
    return [(n-4)*slope for n in range(1,N+1)]


def totals(layers,shift):
    maximum=max(shift)
    for rank in range(A):
        if rank+maximum<=0:
            yield None
        else:
            yield sum(v[max(0,min(A-1,rank+k))] for v,k in zip(layers,shift,strict=True))


def probabilities(layers,lost):
    record=bytearray(16*COUNT)
    w=0
    for slope in INCREASE:
        for number in totals(layers,offsets(slope)):
            pair=(0,0) if number is None else old.quantize(number,lost,old.S,N*old.E)
            struct.pack_into("<QQ",record,w,*pair)
            w+=16
    check(w==len(record))
    return record


def validate(new,info):
    check(info["files"]==sources() and info["grid"]==G and info["options"]==COUNT)
    check(info["binary"]==sha256(new).hexdigest() and len(new)==52*COUNT*16)


def run(raw,packet,base):
    stamp=t.start()
    files=sources()
    policy,_,_,rows=m.audit.read(raw,packet)
    model=old.Branches(policy,rows)
    metadata=h.prior.b.read("reserve","mass")
    check(h.prior.b.read("reserve","verified")["source"]==files["../student_teacher_reserve/selection.json"])
    check(metadata["files"]==old.identity() and sha256(base).hexdigest()==metadata["binary"])
    receipt=addresses()
    clock=dict(prepare=t.elapsed(stamp))
    blobs=[]
    for index,key in enumerate(metadata["streams"]):
        layers,lost=decomposition(model,tuple(key))
        piece=probabilities(layers,lost)
        check(piece[:A*16]==base[index*A*16:(index+1)*A*16])
        blobs.append(piece)
    joined=b"".join(blobs)
    record=dict(files=files,grid=G,options=COUNT,streams=metadata["streams"],codec=receipt,
                binary=sha256(joined).hexdigest(),bytes=len(joined),zero_slope=metadata["binary"])
    validate(joined,record)
    clock["total"]=t.elapsed(stamp)
    return record,joined,clock


if __name__=="__main__":
    result,binary,clock=run(*(Path(v).read_bytes() for v in sys.argv[3:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    with Path(sys.argv[2]).open("xb") as out:
        out.write(binary)
    print(json.dumps(result,indent=2,sort_keys=True))
