"""External panel evaluator. The native client receives only the currently released slice."""
from decimal import Decimal,ROUND_HALF_EVEN
from functools import lru_cache
import gzip
from hashlib import sha1,sha256
import io
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

from removal_study import recompute
from sense_prepare import HERE,check,digest,pin
from year_clock import outcome

COMMIT = "7f402f185cc2435b5e66aed13a3b560ed142e023"
MODES = ("both","reserve","current","later","sign","skip")
OBJECTS = {
    "electricity":("df158a9fff65428ece107200432a72c992d5e4e9","electricity/electricity.txt.gz"),
    "exchange_rate":("d72d0d7a5d5d06ecd1cf4c79396180b2962be101","exchange_rate/exchange_rate.txt.gz"),
    "solar-energy":("08a1f235546b3708309ff4fb544a54bb82e4f5e7","solar-energy/solar_AL.txt.gz"),
    "traffic":("63ddb74bf7602568f36056a0b1a47aa407f0a6fe","traffic/traffic.txt.gz"),
}
PHASES = {"B":tuple(OBJECTS)[:2],"C":tuple(OBJECTS)[2:]}
PLAN = "ffa4b115ae890450a72ca33db94c2d48b7aa8c8cb1038561cb16f7a70d522446"


@lru_cache(maxsize=65536)
def scaled(token):
    v = Decimal(token.decode("ascii"))
    check(v.is_finite() and len(v.as_tuple().digits)<=20 and abs(v)<10**9,"numeric range")
    return int((v*1000000).to_integral_value(rounding=ROUND_HALF_EVEN))


def matrix(repo,name):
    oid,path = OBJECTS[name]
    git = ["git","-C",str(repo),"--no-lazy-fetch"]
    ref = subprocess.check_output(git+["rev-parse",COMMIT+":"+path]).decode("ascii").strip()
    check(ref==oid,"origin")
    raw = subprocess.check_output(git+["cat-file","blob",oid])
    check(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==oid,"data object")
    source = dict(oid=oid,sha256=pin(raw),compressed=len(raw))
    data = []
    with gzip.GzipFile(fileobj=io.BytesIO(raw),mode="rb") as stream:
        for line in stream:
            cells = line.strip().split(b",")
            check(0<len(cells)<=1024 and (not data or len(cells)==len(data[0])),"rectangular")
            data.append(np.fromiter(map(scaled,cells),np.int64,count=len(cells)))
            check(len(data)<=500000,"time span")
    result = np.stack(data)
    source.update(rows=len(result),columns=result.shape[1])
    return result,source


def selected(n):
    return sorted({0,n//2,n-1})


def tasks(x):
    s = np.maximum(1,np.sort(np.abs(np.diff(x[:168],axis=0)),axis=0)[83])
    start = np.arange(168,len(x)-15,17)
    check(len(start)>0,"no tasks")

    def error(delta):
        q = np.minimum(128,(32*np.abs(delta)+s)//(2*s))
        return np.minimum(1024,q*q//4)

    blocks = []
    for offset in (0,2,4,12,14):
        tick = start+offset
        v = error(x[tick+1]-x[tick-1])-error(x[tick+1]-x[tick])-64
        blocks.append(v.astype("<i2"))
    g = np.stack(blocks,axis=2)
    for j in selected(x.shape[1]):
        column = x[:,j].tolist()
        denom = max(1,sorted(abs(column[i+1]-column[i]) for i in range(167))[83])
        truth = [[outcome(*column[i-1:i+2],denom)[2] for i in range(t,t+16,2)]
                 for t in range(168,len(column)-15,17)]
        check(g[:,j,:].tolist()==[v[:3]+v[-2:] for v in truth],"task identity")
    return g


def independent(g,first,next_):
    # For the three declared columns, explicitly remove one settled record at a time.
    eliminated = 0
    for col in selected(g.shape[1]):
        funds = [4096]*6
        bags = [[] for _ in range(8)]
        states = [recompute([]) for _ in bags]
        for t,(av,bv,m,d,e) in enumerate(g[:,col].tolist()):
            a,b,c = int(av>0),int(bv>0),int(m>0)
            x,y = states[a*4+2:a*4+4]
            now = sum(item[0] for bag in bags[a*4+2:a*4+4] for item in bag)
            start = [min(x[1]+y[0],x[0]+y[1])>0,x[0]+y[0]>0,now>0,False,bool(a),False]
            bucket = 4*a+2*b+c
            _,_,n,down,p,up = states[bucket]
            for k,f in enumerate(funds):
                p1 = int(f>=2176 and start[k])
                u = p1*b
                mid = f+u*m
                second = [(down>=0 if u else up>0)]+[n>=0 if u else p>0]*3+[bool(c),False]
                p2 = int(mid>=1088 and second[k])
                check(p1==first[t,col,k] and p2==next_[t,col,k],"independent recomputation")
                v = (min(u,p2) if d<0 else max(u,p2)) if d else u
                funds[k] = mid+v*e
            bags[bucket].append((m,d,e))
            states[bucket] = recompute(bags[bucket])
            eliminated += len(bags[bucket])
    return eliminated


def replay(g,exe):
    steps,count,_ = g.shape
    first = np.empty((steps,count,len(MODES)),dtype="u1")
    second = np.empty_like(first)
    log = sha256()
    with subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=exe.parent) as proc:
        def push(blob):
            log.update(blob)
            check(proc.stdin.write(blob)==len(blob),"client write")
            proc.stdin.flush()

        def read(n):
            blob = proc.stdout.read(n)
            check(len(blob)==n,"client short response")
            log.update(blob)
            return blob

        def vote(row):
            row[:] = np.frombuffer(read(row.size),dtype="u1").reshape(row.shape)
            check(row.max()<=1,"client bit")

        try:
            push(struct.pack("<II",count,steps))
            for t,values in enumerate(g):
                a,b,c,d,e = values.T
                push((a>0).astype("<i2").tobytes())
                vote(first[t])
                push(np.stack((b>0,c),axis=1).astype("<i2").tobytes())
                vote(second[t])
                push(np.stack((np.sign(d),e),axis=1).astype("<i2").tobytes())
            proc.stdin.close()
            final = np.frombuffer(read(count*len(MODES)*4),dtype="<i4").reshape(count,-1)
            check(not proc.stdout.read(1) and proc.wait()==0,"complete stream")
        except BaseException:
            proc.kill()
            raise

    # Audit every debit without reusing the native client's state.
    a,b,c,d,e = (g[:,:,i,None] for i in range(5))
    u = first*(b>0)
    v = np.where(d>0,np.maximum(u,second),np.where(d<0,np.minimum(u,second),u))
    pay1,pay2 = c*u,e*v
    end = np.cumsum(pay1+pay2,axis=0,dtype=np.int32)
    mid = end-pay2
    check(np.all(end[-1]+4096==final),"ending funds")
    check(np.all(mid+4096>=1088*u.astype(np.int32)) and np.all(end>=-4096),"interim funds")
    check(np.all(mid-pay1+4096>=2176*first.astype(np.int32)) and np.all(mid+4096>=1088*second.astype(np.int32)),"reserves")
    check(np.all(first[:,:,(3,5)]==0) and np.all(second[:,:,5]==0),"skip")
    check(np.array_equal(first[:,:,4:5],(a>0)&(mid[:,:,4:5]-pay1[:,:,4:5]+4096>=2176)),"sign one")
    check(np.array_equal(second[:,:,4:5],(c>0)&(mid[:,:,4:5]+4096>=1088)),"sign two")
    totals = {}
    for k,name in enumerate(MODES):
        totals[name] = dict(net=int(end[-1,:,k].sum()),early=int(pay1[:,:,k].sum()),
           late=int(pay2[:,:,k].sum()),offer1=int(first[:,:,k].sum()),offer2=int(second[:,:,k].sum()),
           use1=int(u[:,:,k].sum()),use2=int(v[:,:,k].sum()),change2=int((u[:,:,k]!=v[:,:,k]).sum()),
           low=min(0,int(end[:,:,k].min()),int(mid[:,:,k].min())),exhausted=int((final[:,k]<1088).sum()))
    result = dict(trials=steps*count,steps=steps,transcript=log.hexdigest(),totals=totals,
                  column_digest=pin(end[-1].astype("<i4").tobytes()),
                  checks=dict(columns=selected(count),deleted=independent(g,first,second)))
    result.update(compare(end[-1],steps*count,totals))
    return result


def compare(x,count,totals):
    table = {}
    for k,name in enumerate(MODES[1:],1):
        gap = np.sort((x[:,0]-x[:,k]).astype(np.int64))
        value,left,win,lose = (int(v) for v in (gap.sum(),gap[:-2].sum(),sum(gap>0),sum(gap<0)))
        table[name] = dict(net=value,win=win,tie=len(gap)-win-lose,lose=lose,
                           worst=int(gap[0]),best=int(gap[-1]),without_two=left,
                           passed=value>count and left>0 and win>lose)
    funds = totals["both"]["exhausted"]<=totals["reserve"]["exhausted"]
    return dict(gaps=table,exhaustion_ok=funds,passed=funds and all(v["passed"] for v in table.values()))


def study(repo,phase,exe):
    check(digest(HERE/"PANEL_PROTOCOL.md")==PLAN,"protocol")
    groups = {}
    for name in PHASES[phase]:
        values,meta = matrix(repo,name)
        gains = tasks(values)
        del values
        groups[name] = dict(source=meta,tasks=pin(gains.tobytes()),**replay(gains,exe))
    code = ("panel_client.cpp","panel_run.py","PANEL_PROTOCOL.md","tandem_kernel.json",
            "removal_kernel.json","removal_study.py","year_clock.py")
    return dict(groups=groups,phase=phase,origin=COMMIT,passed=all(v["passed"] for v in groups.values()),
                code={k:digest(HERE/k) for k in code})


if __name__=="__main__":
    print(json.dumps(study(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]).resolve()),
                     sort_keys=True,indent=2))
