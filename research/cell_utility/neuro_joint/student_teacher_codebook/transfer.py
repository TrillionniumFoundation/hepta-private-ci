"""Paired local receiver costs including program size and one-time verification."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import zlib

from . import source as s
from ..student_teacher_packet import peak

a,x,p,HERE,check=s.a,s.x,s.p,s.HERE,s.check
FILES=("codecs.json","formula.py","source.py","transfer.py","child.py","test_transfer.py",
       "../student_teacher_packet/peak.py","../student_teacher_packet/peak_probe.py",
       "../student_teacher_packet/receiver.py","../student_teacher_packet/query.cc",
       "../student_teacher_packet/results.json","../student_teacher_packet/shipping.json")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def frame(body):
    compressed=zlib.compress(body,9)
    return (compressed,True) if len(compressed)<len(body) else (body,False)


def scripts(kind):
    names=[HERE/"child.py",a.HERE/"receiver.py",a.HERE/"peak_probe.py"]
    if kind.startswith("PX"):
        names.append(HERE/"formula.py")
    return names


def send(kind,mode,packet,zipped,target,extra,binary,reference):
    with TemporaryDirectory() as folder:
        root=Path(folder)
        code={f.name:f.read_bytes() for f in scripts(kind)}
        if binary is not None:
            code["kernel.so"]=binary
        if kind=="PXL1":
            check(extra and len(packet)==8)
            (root/"teachers.bin").write_bytes(extra)
        for name,body in code.items():
            (root/name).write_bytes(body)
        digest=x.digest(packet)
        compiled="none" if binary is None else x.digest(binary)
        params=[sys.executable,"-I","-B","child.py",kind,mode,str(int(zipped)),digest,compiled,reference]
        initial=a.a.bit.tree.child_cpu()
        mark=x.source.timestamp()
        task=subprocess.run(params,cwd=root,input=packet,capture_output=True,check=False)
        elapsed=p.interval(mark)
        elapsed["child_cpu"]=a.a.bit.tree.child_cpu()-initial
        if task.returncode:
            raise ValueError(task.stderr.decode())
        check(task.stdout.hex()==target)
        elapsed["receiver"]=json.loads(task.stderr)
        widths={k:len(v) for k,v in code.items()}
        compressed={k:len(zlib.compress(v,9)) for k,v in code.items()}
        return dict(packet=len(packet),sent=digest,compressed=zipped,kernel=compiled,
                    prior=len(extra) if kind=="PXL1" else 0,bytes=widths,zlib=compressed,
                    reply=len(task.stdout),result=target),elapsed


def run():
    files=identity()
    posted=json.loads((HERE/"codecs.json").read_bytes())
    old=json.loads((a.HERE/"shipping.json").read_bytes())
    point=json.loads((a.HERE/"results.json").read_bytes())
    check(s.identity()==posted["files"] and old["files"]==a.identity())
    check(point["files"]==peak.query.identity() and point["tests"][0]["id"]==8748)
    bodies,target,meta,timing=s.frames()
    check(meta==posted["meta"])
    _,_,info,_=a.source()
    with a.l.compiled() as (fn,cc):
        check(cc==old["compiler"])
        direct,_,timing["rebuild"]=a.rebuild(fn,target,info)
    targets={"point":point["tests"][0]["digest"],"table":old["lookup"]}
    libraries={}
    with TemporaryDirectory() as temp:
        path=Path(temp)/"kernel.so"
        for mode,src,compiler in (("point",a.HERE/"query.cc",point["compiler"]),
                                  ("table",a.l.HERE/"law.cc",old["compiler"])):
            check(peak.build(path,src)==compiler["binary"])
            libraries[mode]=path.read_bytes()
    records={}
    timing["transfers"]={}
    bodies={"PKM1":direct,"PKS1":target,**bodies}
    for kind,body in bodies.items():
        mark=x.source.timestamp()
        packet,packed=frame(body)
        clocks=dict(pack=p.interval(mark))
        if kind.startswith("PX"):
            check(x.digest(packet)==posted["codecs"][kind]["compressed" if packed else "raw"])
        else:
            check(packed and x.digest(packet)==old["transfers"][kind+"_zlib"]["wire"])
        reference=x.digest(direct if kind=="PKM1" else target)
        records[kind]={}
        for mode in ("point","table"):
            library=None if kind=="PKM1" else libraries[mode]
            records[kind][mode],clocks[mode]=send(kind,mode,packet,packed,targets[mode],
                                                    bodies["PXT1"][8:],library,reference)
        timing["transfers"][kind]=clocks
        print(kind,file=sys.stderr,flush=True)
    check(files==identity())
    return dict(files=files,records=records),timing


if __name__=="__main__":
    result,timing=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,indent=2,sort_keys=True),file=f)
    print(json.dumps(result,indent=2,sort_keys=True))
