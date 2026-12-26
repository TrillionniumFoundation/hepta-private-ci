"""Produce complementary packet encodings from published exact teacher probabilities."""
from itertools import groupby
from pathlib import Path
import json
import sys
import zlib

from . import formula as d
from ..student_teacher_packet import packet as a

l,x,b,p,check=a.l,a.x,a.a.bit.a,a.p,a.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","source.py","formula.py","test_formula.py",
       "../student_teacher_packet/shipping.json","../student_teacher_packet/packet.py",
       "../student_teacher_bit/law.py","../student_teacher_exchange/projection.json",
       "../student_teacher_alphabet/correction.json","../student_teacher_alphabet/base.json")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def inputs():
    den,profiles=b.probabilities()
    check(den==d.UNIT and len(profiles)==96 and all(len(v)==d.TEACHERS for v in profiles))
    keys=[]
    for j,row in enumerate(profiles[0]):
        check(min(row)>=0 and row[-1]==0 and all(n%4096==0 for n in row))
        key=d.SHAPES.index(tuple(n//4096 for n in row[:-1]))
        check(all(d.weights(d.SHAPES[key],z)==tuple(t[j]) for z,t in enumerate(profiles)))
        keys.append(key)
    data=b"".join(bytes((key,len(list(run)))) for key,run in groupby(keys))
    check(d.expand(data)==[d.SHAPES[key] for key in keys])
    return profiles,keys,data


def frames():
    start=x.source.timestamp()
    weights,corr,info,_=a.source()
    old=a.compact(weights,corr)
    posted=json.loads((a.HERE/"shipping.json").read_bytes())
    check(posted["files"]==a.identity() and posted["lookup"]==info["lookup"])
    check(x.digest(old)==posted["transfers"]["PKS1"]["wire"])
    clocks=dict(parameters=p.interval(start))
    mark=x.source.timestamp()
    profiles,keys,data=inputs()
    clocks["teachers"]=p.interval(mark)
    mark=x.source.timestamp()
    flags=[sum(b.histogram(row,d.UNIT,d.ROUNDS)[6:]) for row in profiles]
    tiny=b"".join(v.to_bytes(60,"little") for v in flags)+old[8:1736]
    clocks["indicators"]=p.interval(mark)
    result={name.decode():name+d.VERSION+frame for name,frame in zip(d.KINDS,(tiny,data,b""),strict=True)}
    check(len(result["PXA1"])==d.MAX_FRAME)
    summary=dict(teachers=len(keys),distinct=len(set(keys)),rows=len(keys)*len(flags),runs=len(data)//2,
                 denominator=str(d.DEN),bits=d.DEN.bit_length(),projected=x.digest(bytes(keys)),digest=x.digest(old))
    return result,old,summary,clocks


def run():
    files=identity()
    bodies,target,meta,clocks=frames()
    codecs={}
    for key,body in bodies.items():
        mark=x.source.timestamp()
        compressed=zlib.compress(body,9)
        times=dict(pack=p.interval(mark))
        mark=x.source.timestamp()
        model=d.open_model(body,bodies["PXT1"][8:] if key=="PXL1" else None)
        times["decode"]=p.interval(mark)
        clocks[key]=times
        check(model==target)
        codecs[key]=dict(bytes=len(body),zlib=len(compressed),raw=x.digest(body),
                         compressed=x.digest(compressed),model=x.digest(model))
    check(files==identity())
    return dict(files=files,meta=meta,codecs=codecs,zlib=zlib.ZLIB_RUNTIME_VERSION),clocks


if __name__=="__main__":
    records,cost=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(cost,sort_keys=True,indent=2),file=f)
    print(json.dumps(records,sort_keys=True,indent=2))
