"""Audit all digits against the frozen correction record. Distinguish undecided from wrong."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import source as s, bounds as b

x,a,p,HERE,check,d=s.x,s.a,s.p,s.HERE,s.check,s.d
FILES=("BOUNDS.md","formula.py","source.py","codecs.json","bounds.py","envelope.py",
       "test_bounds.py","../student_teacher_alphabet/correction.json")
LEVELS=(64,96,128,160,192,224,256)


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def unpack(data):
    check(len(data)==d.MAX_FRAME and data[:8]==b"PXA1"+d.VERSION)
    flags=[int.from_bytes(data[i:i+60],"little") for i in range(8,5768,60)]
    tails=[tuple(int.from_bytes(data[i+j:i+j+6],"little") for j in (0,6,12)) for i in range(5768,len(data),18)]
    return flags,tails


def run():
    files=identity()
    source=json.loads((HERE/"codecs.json").read_bytes())
    check(source["files"]==s.identity())
    raw=json.loads((a.a.HERE/"correction.json").read_bytes())["correction"]
    check(all(shift==63 for row in raw for v,shift in row))
    known=[v for row in raw for v,shift in row]
    data,packet,meta,times=s.frames()
    check(meta==source["meta"] and x.digest(data["PXA1"])==source["codecs"]["PXA1"]["raw"])
    flags,tails=unpack(data["PXA1"])
    check(b.encode(tails,known)==packet)
    records={}
    for h in LEVELS:
        start=x.source.timestamp()
        values,report=b.bounded(flags,d.DEN,tails,h)
        times[h]=p.interval(start)
        failures=[n for n,(v,w) in enumerate(zip(values,known,strict=True)) if v is not None and v!=w]
        report.update(failures=failures)
        if report["certified"]==4608 and not failures:
            check(b.encode(tails,values)==packet)
        records[h]=report
    trials={}
    for method,levels in (("direct",()),("bounded",(192,256)),("fallback",(1,))):
        mark=x.source.timestamp()
        result,observed,status=b.decode(flags,tails,vars(d),source["meta"]["digest"],
                                       "direct" if method=="direct" else "bounded",levels)
        times[method]=p.interval(mark)
        check(result==packet)
        trials[method]=dict(path=status,levels=observed,result=sha256(result).hexdigest())
    check(files==identity())
    return dict(files=files,checkpoints=records,methods=trials),{str(k):v for k,v in times.items()}


if __name__=="__main__":
    report,timing=run()
    with Path(sys.argv[1]).open("x") as target:
        print(json.dumps(timing,sort_keys=True,indent=2),file=target)
    print(json.dumps(report,sort_keys=True,indent=2))
