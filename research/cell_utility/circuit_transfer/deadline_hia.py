"""Per-request deadline kernel, correctness panels and CPU/wall host costs."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import statistics
import struct
import sys
import tempfile
import time

import numpy as np

import deadline as d
from native_head import check,compile_head
from terminal_integer_hia import batch as guarded

FRAME = struct.Struct("<BBBBHBB")
HERE = Path(__file__).resolve().parent
TABLE = (2445,3040,3636)


def build(hia,compiler,tmp):
    return compile_head(hia,compiler,tmp,1,generator=lambda _:(HERE/"deadline.hia").read_bytes())


def rec(code,b,t,obs):
    latency,a,h,_,f = code
    return FRAME.pack(t,latency,a,h,b,f,obs)


def native(c,block):
    n = len(block)//8
    status,ans = c.call(block,n)
    check(status==0 and len(ans)==n,"dispatch")
    return ans


def series(c,buf):
    return b"".join(native(c,buf[j:j+32768]) for j in range(0,len(buf),32768))


def domain(c):
    raw = bytearray()
    actions = bytearray()
    reached = mass = 0
    for code,w in d.domain():
        k = d.select(code,TABLE)[0]
        b = TABLE[d.RATE.index(code[3])]
        touches = 9 if k is not None else 1
        reached += touches
        mass += touches*w
        for t in range(6):
            raw.extend(rec(code,b,t,0))
            actions.append(0 if k is None else 2 if t==k else 1)
        for obs in (1,2,3):
            raw.extend(rec(code,b,6,obs))
            actions.append(0 if k is None or obs==1 else 2+obs)
    result = series(c,bytes(raw))
    check(result==actions,"full public decision")
    return dict(records=len(result),path_positions=reached,weighted_positions=mass,
                actions=sha256(result).hexdigest()),bytes(raw)


def all_bounds(c):
    base = np.zeros((4097,8),dtype=np.uint8)
    values = np.arange(4097,dtype=np.uint16)
    base[:,4] = values&255
    base[:,5] = values>>8
    h = sha256()
    blocks = 0
    for u in range(14,241):
        v = next(j for j in d.PRICE if 6<=u-j<=144)
        base[:,1] = u-v
        base[:,2] = v
        for f in d.FAIL:
            # Solve directly in rational arithmetic for the first strictly useful b.
            p = F(20-f,20)
            cost = F(u,800)+d.GUARD
            t = (6*p+6*cost+F(3,50))*4096/(p*(7+5*cost))
            cutoff = t.numerator//t.denominator
            check(d.lower(u,min(cutoff,4096),f)[0]<=0,"lower endpoint")
            if cutoff<4096:
                check(d.lower(u,cutoff+1,f)[0]>0,"upper endpoint")
            base[:,6] = f
            expected = (values>min(4096,cutoff)).astype(np.uint8).tobytes()
            out = series(c,base.tobytes())
            check(out==expected,"all bounds")
            h.update(out)
            blocks += 1
    return dict(records=blocks*4097,blocks=blocks,actions=h.hexdigest())


def invalid(c):
    n = 0
    def refusal(frame,length,w,reason):
        nonlocal n
        code,body = guarded(c,frame,length,workspace=w)
        check(code==reason and body==b"\xa5"*length,"invalid result")
        n += 1
    good = [4,6,8,8,3636,0,0]
    row = FRAME.pack(*good)
    for index,fault in enumerate(((7,255),(0,5,145,255),(1,7,39,95,255),(9,41,97,254),
                                   (4097,65535),(1,3,4,6,255),(1,2,3,4,255))):
        for item in fault:
            test = good.copy()
            test[index] = item
            other = FRAME.pack(*test)
            for left,right in ((b"",row),(row,b""),(row,row)):
                refusal(left+other+right,1+len(left+right)//8,0,2)
    for msg in (0,4,255):
        refusal(row+FRAME.pack(6,*good[1:-1],msg),2,0,2)
    for buf,sz,w in ((b"",0,0),(row,1,1),(row,0,0),(row[:-1],1,0),
                     (row+b"x",1,0),(row*4097,4097,0),(row,2,0)):
        refusal(buf,sz,w,1)
    check(guarded(c,row*4096,4096,workspace=0)==(0,b"\x02"*4096),"maximal batch")
    return n


def scalar(raw):
    out = bytearray()
    for t,l,a,x,b,f,y in FRAME.iter_unpack(raw):
        check(6<=l<=144 and a in (0,8,40,96) and x in (0,8,40,96) and b<=4096
              and f in (0,2,5) and ((t<6 and y==0) or (t==6 and 1<=y<=3)),"input")
        k,r = (4,a) if a and (not x or a<=x) else (5,x)
        u = l+r
        ok = r and (20-f)*b*(5600+5*u)>(20-f)*19660800+(48+6*u)*81920
        out.append(0 if not ok else (y+2 if y>=2 else 0) if t==6 else 2 if t==k else 1)
    return bytes(out)


def vector(raw):
    t,l,a,x,lo,hi,f,y = np.frombuffer(raw,dtype=np.uint8).reshape(-1,8).astype(np.int64).T
    b = lo+hi*256
    def price(p):
        return (p==0)|(p==8)|(p==40)|(p==96)
    check(np.all((l>=6)&(l<=144)&price(a)&price(x)&(b<=4096)&((f==0)|(f==2)|(f==5))&
                 (((t<6)&(y==0))|((t==6)&(y>=1)&(y<=3)))),"batch input")
    early = (a!=0)&((x==0)|(a<=x))
    u = l+np.where(early,a,x)
    ok = ((a!=0)|(x!=0))&((20-f)*b*(5600+5*u)>(20-f)*19660800+(48+6*u)*81920)
    issue = (t==np.where(early,4,5))
    return np.where(ok,np.where(t==6,np.where(y>=2,y+2,0),1+issue),0).astype(np.uint8).tobytes()


def timing(c,raw):
    report = {}
    for n,loops in ((1,16000),(4096,48)):
        frame = raw[:n*8]
        if n==1:
            frame = FRAME.pack(4,6,8,8,3636,0,0)
        fun = {"python":scalar,"hia":lambda x:native(c,x)}
        if n!=1:
            fun["numpy"] = vector
        expected = scalar(frame)
        for fn in fun.values():
            check(fn(frame)==expected,"bench")
        rows = {k:[] for k in fun}
        for i in range(7):
            order = list(fun)
            shift = i%len(order)
            for k in order[shift:]+order[:shift]:
                fn = fun[k]
                wall,cpu = time.perf_counter_ns(),time.process_time_ns()
                for _ in range(loops):
                    y = fn(frame)
                rows[k].append([time.perf_counter_ns()-wall,time.process_time_ns()-cpu])
                check(y==expected,"bench repeat")
        report[str(n)] = dict(loops=loops,total_ns=rows,wall_ns_per_row={
               k:statistics.median(w for w,_ in v)/(loops*n) for k,v in rows.items()})
    return report


def run(hia,compiler,replay=None):
    with tempfile.TemporaryDirectory() as tmp:
        kernel,meta = build(hia,compiler,Path(tmp))
        a,raw = domain(kernel)
        check(series(kernel,raw)==scalar(raw)==vector(raw),"all decisions")
        record = dict(native=meta,public=a,bounds=all_bounds(kernel),rejected=invalid(kernel),
                      timing=timing(kernel,raw),production=False)
        if replay is not None:
            record["original"] = replay(kernel)
        return record


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
