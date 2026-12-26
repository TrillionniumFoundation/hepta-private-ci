"""Distribution of public re-entry states and a fixed-width bit-vector cost comparator."""
from hashlib import sha256
from itertools import accumulate
import json
from pathlib import Path
import sys

from ..student_teacher_reserve import mass

h,m,S,G,t=mass.h,mass.m,mass.S,mass.G,mass.t
H,O,I,Z=m.KINDS
Y,TY="Y","TY"
SIZES={Y:2141+6,TY:7*2141+6}
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","observe.py","test_observe.py","../student_teacher_masks/history.py",
       "../student_teacher_masks/history.json","../student_teacher_reserve/mass.py",
       "../student_teacher_reserve/mass.json","../student_teacher_reserve/audit.json")


def check(valid):
    if not valid:
        raise ArithmeticError("invalid retry-observation representation")


def identity():
    return {v:sha256((HERE/v).read_bytes()).hexdigest() for v in FILES}


def position(kind,klass,stop=None,y=None):
    size=SIZES[kind]
    if klass is not None:
        check(2<=klass<=7 and stop is None and y is None)
        return size-6+klass-2
    check(1<=stop<=7 and -1605<=y<=535)
    return (stop-1)*2141*int(kind==TY)+y+1605


def pack(kind,bits):
    check(len(bits)==SIZES[kind])
    payload=bytearray((len(bits)+7)//8)
    for index,item in enumerate(bits):
        check(item in (0,1))
        if item:
            payload[index//8]|=1<<(index&7)
    return bytes(payload)


def validate(kind,payload):
    size=SIZES[kind]
    check(type(payload) is bytes and len(payload)==(size+7)//8 and int.from_bytes(payload,"little")<1<<size)


def choose(payload,index):
    return payload[index//8]>>(index&7)&1


def receipt(kind):
    count=SIZES[kind]
    ids=[position(kind,None,n,x) for n in range(1,8) for x in range(-1605,536)]
    tail=[position(kind,k) for k in range(2,8)]
    check(len(set(ids+tail))==count and min(ids)==0 and max(tail)==count-1)
    # Branch labels, binary address and complement separate every legal pair.
    digest=sha256()
    vectors=0
    reads=0
    for bit in range(count.bit_length()):
        for invert in (0,1):
            wanted=[(j>>bit&1)^invert for j in range(count)]
            payload=pack(kind,wanted)
            validate(kind,payload)
            digest.update(payload)
            control=int.from_bytes(payload,"little")
            for j in range(count):
                check(choose(payload,j)==wanted[j] and control>>j&1==wanted[j])
                reads+=1
            vectors+=1
    return dict(bytes=(count+7)//8,bits=count,vectors=vectors,reads=reads,digest=digest.hexdigest())


def observations(raw,packet,binary):
    policy,_,_,laws=m.audit.read(raw,packet)
    calc=mass.Branches(policy,laws)
    stop=h.prior.b.read("reserve","mass")
    check(h.prior.b.read("reserve","audit")["source"]==identity()["../student_teacher_reserve/mass.json"])
    curves=mass.pieces(binary,stop)
    history=h.prior.b.read("masks","history")
    check(history["files"]==h.identity())
    output={}
    report={}
    for source,target in ((Z,H),(H,Z)):
        index=m.KINDS.index(source)
        prefix=(index,)*7
        state=source+"_to_"+target
        buckets=history["paths"][state][32]
        rows=[]
        previous=[0]*2141
        for n in range(1,8):
            still,mass_so_far,accepted=calc.path(prefix[:n])
            row=[x-y for x,y in zip(mass_so_far,previous,strict=True)]
            check(min(row)>=0 and not row[0])
            rows.append(row)
            previous=mass_so_far
        check(not any(still))
        lost=S-sum(previous)-accepted
        check(0<=lost<=7*calc.rounding)
        check(previous==list(map(sum,zip(*rows,strict=True))))
        for i,(amount,bound) in enumerate(zip(accumulate(previous),curves[state][7],strict=True)):
            pair=(0,0) if i==0 else mass.quantize(amount,lost,S,7*m.E)
            check(pair==bound)
        raw_by_state={Y:previous,TY:[z for row in rows for z in row]}
        output[source]=(raw_by_state,lost,buckets[2:])
        report[source]=dict(rounding=lost,scale=S,by_time=list(map(sum,rows)),
                            terminal={k:sha256(b"".join(x.to_bytes(16,"little") for x in r)).hexdigest()
                                      for k,r in raw_by_state.items()},later=buckets[2:])
    return output,report


def run(raw,packet,binary):
    start=t.start()
    files=identity()
    _,law=observations(raw,packet,binary)
    clock=dict(model=t.elapsed(start))
    bodies={k:receipt(k) for k in (Y,TY)}
    check(bodies[Y]["bytes"]==269 and bodies[TY]["bytes"]==1875)
    check(files==identity())
    clock["total"]=t.elapsed(start)
    return dict(files=files,law=law,vector=bodies),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
