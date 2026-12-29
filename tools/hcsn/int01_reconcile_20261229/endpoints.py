"""Exercise temporal Q61 endpoints with the fixed native image and actual HIA interpreter."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_reconcile_20261229'
sys.path.insert(0,str(HERE.parent/'int01_online_20261229'))
from online_job import core,fixture,need,sha,job
from coupled import load,interpret

S=1<<64
F=1<<37
H=1<<27
T=86400000000


def trunc(x,y):
    return (1 if x>=0 else -1)*(abs(x)//y)


def packets():
    extremes=[(S,H),(-S,-H),(S,-H),(-S,H),(0,H),(0,-H),(S,0),(-S,0)]
    near=[(F-1,1),(1-F,-1),(1,-1),(-1,1),(F+1,-1),(-F-1,1),(1,0),(-1,0)]
    for tau,dt in [(1,1),(T,1),(T,T),(1,S-2),(T,S-2),(T,S-1)]:
        for lanes in [extremes,near]:
            src=bytearray()
            reply=bytearray()
            for old,d in lanes:
                x=trunc(old*tau+dt*d*F,tau+dt)
                src.extend(old.to_bytes(16,'big',signed=True)+struct.pack('>qQQ',d,tau,dt))
                reply.extend(x.to_bytes(16,'big',signed=True)+struct.pack('>q',trunc(x,F)))
            yield bytes(src),bytes(reply)


def check(repo,compiler,library):
    files=fixture(repo,compiler)
    files['trace.so']=library.read_bytes()
    need(sha(files['trace.so'])==core.LIBRARY,'image')
    records=[]
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        root=Path(tmp)
        for k,v in files.items():
            path=root/k
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(v)
        vm,identity,service,fn=load(root)
        for request,answer in packets():
            real=interpret(vm,request)
            native=b''.join(service.step(fn,request[i:i+40]) for i in range(0,320,40))
            need(real==native==answer,'endpoint')
            records.append(dict(request=request.hex(),response=real.hex()))
        need(vm.modules()==identity['modules'],'module closure')
    return dict(cases=records,lanes=8*len(records),identity=sha(job.canonical(identity)),native=core.LIBRARY)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','compiler','library'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(check(a.repo,a.compiler,a.library),sort_keys=True,indent=2))
