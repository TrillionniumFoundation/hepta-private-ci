"""Measure both accelerated reconstruction routes before on-demand and full consumption."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import zlib

from . import measure as m,transfer as t

x,s,d,p,HERE,check,a=m.x,m.s,m.d,m.p,m.HERE,m.check,m.s.a
FILES=("results.json","runtime.json","codecs.json","envelope.json","fixed.json",
       "transfer.py","child.py","formula.py","native.py","bounds.py","fixed.cc",
       "measure.py","fast.py","fast_child.py","test_fast.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def bundle(kind,library,fixed):
    scripts=t.scripts(kind)+[HERE/"fast_child.py",HERE/"bounds.py"]
    code={f.name:f.read_bytes() for f in scripts}
    code["kernel.so"]=library
    if kind!="PXA1":
        code.update({"fixed.so":fixed,"native.py":(HERE/"native.py").read_bytes()})
    return code


def send(key,mode,method,bodies,before,fixed,library,model):
    payload,packed=t.frame(bodies[key])
    ref=before["records"][key][mode]
    check(x.digest(payload)==ref["sent"] and packed==ref["compressed"])
    check(ref["kernel"]==x.digest(library))
    code=bundle(key,library,fixed)
    with TemporaryDirectory() as folder:
        root=Path(folder)
        for name,body in code.items():
            (root/name).write_bytes(body)
        if key=="PXL1":
            (root/"teachers.bin").write_bytes(bodies["PXT1"][8:])
        source=x.digest(fixed) if "fixed.so" in code else "none"
        cmd=[sys.executable,"-I","-B","fast_child.py",key,mode,str(int(packed)),ref["sent"],ref["kernel"],
             model,method,source]
        cpu=a.a.bit.tree.child_cpu()
        start=x.source.timestamp()
        task=subprocess.run(cmd,cwd=root,input=payload,capture_output=True,check=False)
        elapsed=p.interval(start)
        elapsed["child_cpu"]=a.a.bit.tree.child_cpu()-cpu
        if task.returncode:
            raise ValueError(task.stderr.decode())
        report=json.loads(task.stderr)
        elapsed["receiver"]=report.pop("clock")
        check(task.stdout.hex()==ref["result"] and ref["reply"]==len(task.stdout)==32)
        meta=dict(sent=x.digest(payload),packet=len(payload),result=task.stdout.hex(),reply=len(task.stdout),
                  prior=ref["prior"],bytes={k:len(v) for k,v in code.items()},
                  zlib={k:len(zlib.compress(v,9)) for k,v in code.items()},**report)
        return meta,elapsed


def run():
    files=identity()
    old=json.loads((HERE/"results.json").read_bytes())
    fix=json.loads((HERE/"fixed.json").read_bytes())
    limits=json.loads((HERE/"envelope.json").read_bytes())
    record=json.loads((HERE/"codecs.json").read_bytes())
    check(old["files"]==t.identity() and fix["files"]==m.identity())
    check(limits["files"]==m.e.identity() and record["files"]==s.identity())
    bodies,expected,meta,clock=s.frames()
    check(x.digest(expected)==fix["model"] and meta==record["meta"])
    with m.compiled() as (_,info,fixed):
        check(info==fix["compiler"])
    libraries={}
    with TemporaryDirectory() as folder:
        path=Path(folder)/"kernel.so"
        for mode,src in (("point",a.HERE/"query.cc"),("table",a.l.HERE/"law.cc")):
            t.peak.build(path,src)
            libraries[mode]=path.read_bytes()
    outcomes={}
    for j,key in enumerate(("PXA1","PXT1","PXL1")):
        result={}
        for k,mode in enumerate(("point","table")):
            methods=["direct","bounded"]
            if (j+k)%2:
                methods.reverse()
            for method in methods:
                trial=f"{mode}_{method}"
                result[trial],clock[f"{key}_{trial}"]=send(key,mode,method,bodies,old,fixed,libraries[mode],fix["model"])
                print(key,trial,result[trial]["route"],file=sys.stderr,flush=True)
        outcomes[key]=result
    check(files==identity())
    return dict(files=files,records=outcomes),clock


if __name__=="__main__":
    records,cost=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(cost,sort_keys=True,indent=2),file=f)
    print(json.dumps(records,sort_keys=True,indent=2))
