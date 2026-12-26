"""Send each compressed packet to a fresh process with no lookup files in its working directory."""
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import zlib

from . import packet as a

x,p,check,HERE=a.x,a.p,a.check,a.HERE
FILES=("shipping.json","packet.py","wire.py","receiver.py","isolate.py","test_receiver.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def send(body,kind,artifact,record):
    payload=zlib.compress(body,9)
    expected=record["transfers"][kind+"_zlib"]
    check(x.digest(payload)==expected["wire"])
    with TemporaryDirectory() as folder:
        working=Path(folder)
        worker=working/"receiver.py"
        worker.write_bytes((HERE/"receiver.py").read_bytes())
        kernel=working/"law.so"
        digest="none"
        if kind=="PKS1":
            kernel.write_bytes(artifact.read_bytes())
            digest=x.digest(kernel.read_bytes())
            check(digest==record["compiler"]["binary"])
        before=a.a.bit.tree.child_cpu()
        begin=x.source.timestamp()
        proc=subprocess.run([sys.executable,"-I","-B",str(worker),kind,expected["wire"],str(kernel),digest],
                            input=payload,capture_output=True,check=True,cwd=working)
        timings=p.interval(begin)
        timings["child_cpu"]=a.a.bit.tree.child_cpu()-before
        timings["receiver"]=json.loads(proc.stderr)
        check(proc.stdout.hex()==record["lookup"] and len(proc.stdout)==32)
    return dict(sent=len(payload),receipt=len(proc.stdout),digest=proc.stdout.hex(),
                kernel_bytes=artifact.stat().st_size if kind=="PKS1" else 0),timings


def artifact_in(folder,compiler):
    native=Path(which("g++"))
    check(x.digest(native.read_bytes())==compiler["compiler"])
    dest=Path(folder)/"law.so"
    subprocess.run([native,*compiler["flags"],"law.cc",*compiler["links"],"-o",dest],cwd=a.l.HERE,check=True)
    check(x.digest(dest.read_bytes())==compiler["binary"])
    return dest


def run(payload):
    files=identity()
    record=json.loads((HERE/"shipping.json").read_bytes())
    check(record["files"]==a.identity() and x.digest(payload)==record["transfers"]["PKS1"]["wire"])
    _,_,info,_=a.source()
    results,costs={},{}
    with a.l.compiled() as (fn,compiler), TemporaryDirectory() as folder:
        check(compiler==record["compiler"])
        original=artifact_in(folder,compiler)
        # Construct the sender's direct packet once. The child has only the selected payload.
        direct,_,costs["sender_preparation"]=a.rebuild(fn,payload,info)
        for kind,body in (("PKS1",payload),("PKM1",direct)):
            results[kind],costs[kind]=send(body,kind,original,record)
    check(files==identity())
    return dict(files=files,transfers=results),costs


if __name__=="__main__":
    result,clock=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
