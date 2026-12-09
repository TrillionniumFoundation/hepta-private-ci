"""Reconstruct the diagnostic inputs from the publication and rerun only scalar arithmetic."""
import gzip, hashlib, io, json, math, os, subprocess, sys, tarfile, tempfile
from pathlib import Path


def unpack(archive, target, members):
    with tarfile.open(archive) as tar:
        for n,dest in members.items():
            blob=tar.extractfile(n).read();dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as f:f.write(blob)


def main():
    here=Path(__file__).resolve().parent;parent=here.parent
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp);i=d/"inputs"
        files={"PLAN.json":d/"PLAN.json","FREEZE.json":d/"FREEZE.json","diagnose.py":d/"diagnose.py"}
        for r in (0,1):
            for a in range(3):
                n="r"+str(r)+"-init-"+str(a)+".npz";files["inputs/"+n]=i/n
        unpack(here/"frozen-diagnostic-and-initials.tar.gz",d,files)
        orig={"run/hmm-repeat-"+str(r)+".zip":i/("r"+str(r)+"-core.zip") for r in (0,1)}
        got={"readback/verified-members/hmm-repeat-"+str(r)+".zip":i/("r"+str(r)+"-members.zip") for r in (0,1)}
        unpack(parent/"original-data.tar.gz",d,orig);unpack(parent/"recovered-members.tar.gz",d,got)
        unpack(parent/"source-and-protocol.tar.gz",d,{"source-payload.tar.gz":d/"source-payload.tar.gz","rog_population_readback.py":d/"rog_population_readback.py"})
        unpack(d/"source-payload.tar.gz",d,{"independent_readback.py":d/"independent_readback.py"})
        pins=json.loads((d/"FREEZE.json").read_bytes())
        assert all(hashlib.sha256((d/n).read_bytes()).hexdigest()==v["sha256"] for n,v in pins.items())
        done=subprocess.run([sys.executable,str(d/"diagnose.py"),str(d)],cwd=d,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"),capture_output=True,timeout=60,check=True)
        expected=json.loads((here/"RESULT.json").read_bytes());actual=json.loads(done.stdout)
        def eq(a,b):
            if type(a) is not type(b):return False
            if isinstance(a,float):return math.isclose(a,b,rel_tol=5e-13,abs_tol=5e-13)
            if isinstance(a,dict):return a.keys()==b.keys() and all(eq(a[k],b[k]) for k in a)
            if isinstance(a,list):return len(a)==len(b) and all(eq(x,y) for x,y in zip(a,b))
            return a==b
        assert eq(expected,actual)
        print("two closed-form fits, eight saved initial/terminal predictor profiles, two constructed witnesses and complete scalar output verified")


if __name__=="__main__":main()
