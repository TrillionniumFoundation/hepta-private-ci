"""Check a complete fixed set and a constructive history for TemporalTrace V2.

Only the unmodified scalar Rust function is compiled from the pinned module.
The arithmetic reference uses Python integers and the direct convex combination.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

F=2**37
H=2**27
T=86400000000
MAX=2**64-1
PIN="e1a1f48364d34bff7d273d05292ec8b96446bf51eeaa35510ab0a80d33c84c61"

DRIVER="""
fn main() {
    use std::io::BufRead;
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut it = line.split_whitespace().map(|q| q.parse::<i128>().unwrap());
        let x = integrate_q61(it.next().unwrap(), it.next().unwrap(),
                              it.next().unwrap(), it.next().unwrap());
        assert!(it.next().is_none());
        println!("{}", x);
    }
}
"""


def need(ok):
    if not ok:
        raise ValueError("numeric check")


def trunc(n,d):
    return n//d if n>=0 else -((-n)//d)


def ceil(n,d):
    return (n+d-1)//d


def step(old,drive,tau,dt):
    need(abs(old)<=H*F and abs(drive)<=H*F and drive%F==0 and
         1<=tau<=T and 1<=dt<=MAX-1)
    return trunc(tau*old+dt*drive,tau+dt)


def interval(d,tau,dt):
    if d==0:
        return 0,0
    n=ceil(tau,dt)
    return (d*F-n,d*F) if d>0 else (d*F,d*F+n)


def reach(d,tau,j):
    # Return a Q24 initialization drive and at most 37 later positive intervals.
    need(1<=abs(d)<=H and 0<=j<=tau)
    if not j:
        return d,[]
    distance=F
    deltas=[]
    while distance>=2*j:
        distance//=2
        deltas.append(tau)
    if distance>j:
        deltas.append(ceil(tau*(distance-j),j))
    need(len(deltas)<=37 and all(0<dt<=tau for dt in deltas))
    return d-(1 if d>0 else -1),deltas


def vectors():
    cases=set()
    reached=longest=projections=extremes=0
    def record(x,d,t,dt):
        value=step(x,d*F,t,dt)
        cases.add((x,d*F,t,dt,value))
        return value
    for t in (*range(1,33),63,64,65,997,1000003,2**32-1,2**36,T):
        for dt in sorted({1,2,3,7,31,63,127,t,max(1,t-1),t+1,2**32,T,MAX-1}):
            for d in (-H,-2,-1,0,1,2,H):
                lo,hi=interval(d,t,dt)
                fixed=hi-lo
                checks={lo-1,hi+1,lo,hi,(lo+hi)//2,0,-H*F,H*F,-1,1}
                if fixed<=127:
                    checks.update(range(lo,hi+1))
                for x in checks:
                    if abs(x)>H*F:
                        continue
                    z=record(x,d,t,dt)
                    need((z==x)==(lo<=x<=hi))
                    need((x<lo and x<z<=lo) or (x>hi and hi<=z<x) or (lo<=x<=hi and z==x))
                    extremes+=int(dt==MAX-1)
                if not d or dt==MAX-1:
                    continue
                offsets={0,1,fixed,fixed//2,max(0,fixed-1)}
                offsets.update(1<<k for k in range(37) if 1<<k<=fixed)
                if fixed<=127:
                    offsets.update(range(fixed+1))
                for j in offsets:
                    init,ds=reach(d,t,j)
                    need(abs(init)<=H and 1+sum(ds)+dt<=MAX)
                    x=init*F
                    for u in ds:
                        x=record(x,d,t,u)
                    target=d*F-j*(1 if d>0 else -1)
                    need(x==target and record(x,d,t,dt)==x)
                    need(trunc(x,F)==init)
                    projections+=int(trunc(x,F)!=d)
                    reached+=1
                    longest=max(longest,len(ds))
    return sorted(cases),dict(constructed_histories=reached,projection_differs=projections,
        max_prepare_steps=longest,extreme_clock_checks=extremes)


def check(src):
    raw=src.read_bytes()
    need(hashlib.sha256(raw).hexdigest()==PIN)
    start=raw.index(b"fn integrate_q61(")
    end=raw.index(b"\n}",start)+2
    code=raw[start:end]
    rows,out=vectors()
    payload="".join("%d %d %d %d\n"%r[:4] for r in rows).encode()
    expected="".join("%d\n"%r[4] for r in rows).encode()
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/"test.rs").write_bytes(code+DRIVER.encode())
        for level in ("0","3"):
            exe=p/("trace"+level)
            subprocess.run(["rustc","--edition=2021","-C","linker=gcc","-C","opt-level="+level,"-C",
                "overflow-checks=yes",str(p/"test.rs"),"-o",str(exe)],check=True,timeout=60)
            got=subprocess.check_output([str(exe)],input=payload,timeout=60)
            need(got==expected)
    return dict(out,distinct_inputs=len(rows),source_sha256=PIN,
        fn_sha256=hashlib.sha256(code).hexdigest(),input_sha256=hashlib.sha256(payload).hexdigest(),
        output_sha256=hashlib.sha256(expected).hexdigest(),opt_levels=[0,3],
        max_fixed_states_nonzero=T+1,full_owner_executed=False)


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True,indent=2))
