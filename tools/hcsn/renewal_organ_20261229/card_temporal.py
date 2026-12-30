"""All 1,024 five-bit transitions at one fixed coordinate in each of three steps."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
from contextlib import contextmanager
from pathlib import Path
from hashlib import sha256
import argparse,json,sys
import numpy as np


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def payload(u,v):
    high,low=divmod(u,4)
    if low==2:
        a=bytes([0xe5,0x80+high,0x80])
    else:
        right={0:b"0",1:b"A",3:b"\xe5\x80\x80"}[low]
        a=b"A"+bytes([ord("H")+high])+right
    b=a.ljust(8,b"A")+bytes([0xe5,0x80,0x80+v])+b"AAA"
    check(len(b)==14 and b.decode().isprintable(),"UTF-8")
    return b


@contextmanager
def exact_large_dots(ep,audit):
    original=ep.contract
    cache={}
    def norm2(z):
        m=ep.maxabs(z)
        check(z.dtype==np.int64 and m*z.shape[1]<1<<63 and
              int(np.abs(z).sum(axis=1).max())*m<1<<63,"norm")
        return int(np.einsum("ik,ik->i",z,z,optimize=False).max())
    def dot(a,w,shift):
        if w.shape!=(1024,1024):
            return original(a,w,shift)
        check(ep.maxabs(a)*ep.maxabs(w)*1024<1<<62,"original bound")
        if id(w) not in cache:
            cache[id(w)]=(w,w.astype(float),norm2(w))
        _,wf,n=cache[id(w)]
        if n*norm2(a)>=1<<106:
            audit["integer_fallbacks"]+=1
            return original(a,w,shift)
        audit["exact_gemm_calls"]+=1
        return (a.astype(float)@wf.T)/(1<<shift)
    try:
        ep.contract=dot
        yield
    finally:
        ep.contract=original


def main():
    p=argparse.ArgumentParser()
    p.add_argument("package",type=Path)
    p.add_argument("--native",type=Path)
    args=p.parse_args()
    root=args.package.resolve()
    sys.path.insert(0,str(root))
    import card_run as run,card_field as f
    run.demo.verify()
    eng=f.h.CarryNative(args.native) if args.native else f.h.CarryAssembly()
    field=f.parent()
    lines=[]; target=[]
    for u in range(32):
        for v in range(32):
            b=payload(u,v)
            lines.extend(['play music "'+b.decode()+'"','查询天气「'+b.decode()+'」'])
            target.extend([(4,0,b),(3,1,b)])
    counts=np.zeros((3,32,32),int)
    rows=[]; packets=[]
    audit=dict(exact_gemm_calls=0,integer_fallbacks=0)
    for i in range(0,len(lines),256):
        part=lines[i:i+256]
        with exact_large_dots(run.ep,audit):
            received,log=run.deliver(eng,field,part,"local",False)
        check(received==target[i:i+256],"delivery")
        rows.extend(f.frame(j%2,r) for j,r in enumerate(received))
        packets.append(log)
    events=np.asarray(rows).reshape(-1,4,14)
    for pair in events:
        for t in range(3):
            counts[t,pair[t,5],pair[t+1,5]]+=1
    check(np.all(counts==1),"coverage")
    # Run four concrete orders through both schedulers, compare the complete reports.
    probe=[s for i in (0,31,32*13+17,1023) for s in lines[2*i:2*i+2]]
    slow=run.deliver(eng,field,probe,"local",False)
    with exact_large_dots(run.ep,audit):
        fast=run.deliver(eng,field,probe,"local",False)
    check(slow==fast,"exact GEMM regression")
    result=dict(manifest=sha256((root/"SHA256SUMS").read_bytes()).hexdigest(),
                labels=[4,3],slot_coordinate=5,backend=eng.backend,orders=len(events),
                transitions_per_step=(counts>0).sum((1,2)).tolist(),occurrences_per_transition=1,
                audit=audit,original_integer_crosscheck=4,h_calls_including_crosscheck=eng.calls,
                totals={k:sum(log[k] for log in packets) for k in
                        ("comparisons","symbols","resumed","sql_reopened")},
                trajectories=[log["trajectory"] for log in packets],
                all_exact=True,devices=0,services=0)
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
