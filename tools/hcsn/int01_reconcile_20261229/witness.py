"""Construct reachable one-bit divergent histories at both measured Cell time constants."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from endpoints import F,S,T,core,fixture,interpret,load,need,sha,trunc

P=30001


def branches():
    cases={T:(2,[(2,T*((1<<20)-1)),(2,T*((1<<17)-1)),(1,2*T),(0,T//3)]),
           P:(5,[(5,F-P),(1,P*P-P),(-3,1)])}
    for tau,(start,steps) in cases.items():
        old=[(start+i)*F for i in range(8)]
        timestamp=1
        for step,(drive,dt) in enumerate(steps,2):
            timestamp+=dt
            need(1<timestamp<S,'positive clocks')
            d=[drive+2*(i//2) for i in range(8)]
            x=[trunc(tau*v+dt*q*F,tau+dt) for v,q in zip(old,d,strict=True)]
            p=[trunc(a,F) for a in x]
            request=b''.join(v.to_bytes(16,'big',signed=True)+struct.pack('>qQQ',q,tau,dt)
                             for v,q in zip(old,d,strict=True))
            response=b''.join(v.to_bytes(16,'big',signed=True)+struct.pack('>q',q)
                              for v,q in zip(x,p,strict=True))
            if step==len(steps):
                need(all((x[i]^x[i+1])==1 and p[i]==p[i+1] for i in range(0,8,2)),'same projection')
            if step==len(steps)+1:
                need(p==list(range(8)) and all(x[i+1]-x[i]==1 for i in range(0,8,2)),'future split')
            yield dict(tau=tau,index=step,clock=timestamp,dt=dt,old0=old[0],old1=old[1],drive0=drive,
                       next0=x[0],next1=x[1],q0=p[0],q1=p[1],request=request.hex(),response=response.hex())
            old=x


def run(repo,compiler,library):
    files=fixture(repo,compiler)
    files['trace.so']=library.read_bytes()
    need(sha(files['trace.so'])==core.LIBRARY,'native')
    rows=list(branches())
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        root=Path(tmp)
        for k,v in files.items():
            path=root/k
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(v)
        vm,identity,service,fn=load(root)
        for row in rows:
            src=bytes.fromhex(row['request'])
            actual=interpret(vm,src)
            native=b''.join(service.step(fn,src[i:i+40]) for i in range(0,320,40))
            need(actual==native and actual.hex()==row['response'],'exact one-bit trace')
        need(vm.modules()==identity['modules'],'interpreter identity')
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','compiler','library'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.repo,a.compiler,a.library),indent=2,sort_keys=True))
