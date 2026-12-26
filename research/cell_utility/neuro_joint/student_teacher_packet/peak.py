"""Use a post-exec high-water mark. getrusage can include the transient parent image."""
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import zlib

from . import packet as a,query

x,p,HERE,check=a.x,a.p,a.HERE,a.check
FILES=("shipping.json","results.json","receiver.py","peak.py","peak_probe.py","test_peak.py",
       "query.py","query.cc","packet.py","wire.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def build(path,source):
    source_dir=source.parent
    compiler=Path(which("g++"))
    subprocess.run([compiler,"-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared",
                    source.name,"-lgmpxx","-lgmp","-o",path],cwd=source_dir,check=True)
    return x.digest(path.read_bytes())


def probe(mode,packet,digest,expected,library):
    with TemporaryDirectory() as folder:
        root=Path(folder)
        for name in ("peak_probe.py","receiver.py"):
            (root/name).write_bytes((HERE/name).read_bytes())
        kernel=root/"kernel.so"
        binary="none"
        if mode!="direct":
            source=a.l.HERE/"law.cc" if mode=="rebuild" else HERE/"query.cc"
            binary=build(kernel,source)
            check(binary==library["binary"])
        start=x.source.timestamp()
        process=subprocess.run([sys.executable,"-I","-B","peak_probe.py",mode,digest,str(kernel),binary],
                               cwd=root,input=packet,capture_output=True,check=True)
        timing=p.interval(start)
        timing["child"]=json.loads(process.stderr)
        check(process.stdout.hex()==expected)
        return dict(sent=len(packet),receipt=len(process.stdout),digest=expected),timing


def run(payload):
    files=identity()
    posted=json.loads((HERE/"shipping.json").read_bytes())
    selected=json.loads((HERE/"results.json").read_bytes())
    check(posted["files"]==a.identity() and selected["files"]==query.identity())
    check(x.digest(payload)==posted["transfers"]["PKS1"]["wire"])
    _,_,info,_=a.source()
    with a.l.compiled() as (fn,cc):
        check(cc==posted["compiler"])
        whole,_,_=a.rebuild(fn,payload,info)
    records,clocks={},{}
    for mode in ("direct","rebuild","point"):
        key="PKM1_zlib" if mode=="direct" else "PKS1_zlib"
        packet=zlib.compress(whole if mode=="direct" else payload,9)
        digest=posted["transfers"][key]["wire"]
        expected=posted["lookup"]
        compiler=posted["compiler"]
        if mode=="point":
            sample=selected["tests"][0]
            check(sample["id"]==8748 and sample["terms"]==766)
            expected=sample["digest"]
            compiler=selected["compiler"]
        records[mode],clocks[mode]=probe(mode,packet,digest,expected,compiler)
    check(files==identity())
    return dict(files=files,records=records),clocks


if __name__=="__main__":
    result,clock=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as output:
        print(json.dumps(clock,sort_keys=True,indent=2),file=output)
    print(json.dumps(result,sort_keys=True,indent=2))
