"""Use the native paired statistic to choose every range action and swap."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from artifact_set import sealed_load

HERE=Path(__file__).resolve().parent
BAD=2**64-1
WIDTH=262144
OFFSET=12*WIDTH
N=4096
POS=(-72,-5,0,5,72)
LIMIT=144*WIDTH**2
CUTOFF=132*8900**2


def check(ok):
    if not ok:
        raise ValueError("range replay")


def paired(x,y):
    return (x<<32)|y


def tests(op):
    counts=[0,0]
    for n in (0,1,2,3,4,65535):
        for s in (0,1,CUTOFF-1,CUTOFF,CUTOFF+1,LIMIT,LIMIT+1):
            if n*s>=2**48:
                continue
            for lo,hi in ((0,0),(0,1),(2,1),(2,4),(0,2*WIDTH),(0,2*WIDTH+1),
                          (2*WIDTH,2*WIDTH),(2**32-1,2**32-1)):
                for a in (0,1,11*lo+hi,lo+11*hi,2*OFFSET,2*OFFSET+1):
                    if a>=2**32:
                        continue
                    for b in (0,2*OFFSET,2*OFFSET+1):
                        ok=(1<=n<=3 and lo<=hi<=2*WIDTH and 11*lo+hi<=a<=lo+11*hi
                            and b<=2*OFFSET and s<=LIMIT)
                        v=op(paired(lo,hi),paired(a,b),(n<<48)+n*s)
                        if not ok:
                            check(v==BAD)
                        elif s>=CUTOFF:
                            check(v==paired(1,24*(lo+hi)+2*b))
                        else:
                            check(v==3*(a+b))
                        counts[int(ok)]+=1
    return counts


def run(native):
    raw=(HERE/"rangepair.json").read_bytes()
    check(raw==(native/"manifest.json").read_bytes())
    artifact=json.loads(raw)["artifacts"]["rangepair"]
    check(sha256((HERE/artifact["source"]).read_bytes()).hexdigest()==artifact["source_sha256"])
    keep=[]
    op=sealed_load(native/"rangepair.so",artifact,keep,{"rangepair":3})["rangepair"]
    rejected,accepted=tests(op)
    lock=json.loads((HERE/"range_lock.json").read_bytes())
    all_data=subprocess.check_output(["node","range_export.mjs"],cwd=HERE)
    buffer=memoryview(all_data)
    def consume(shape,kind="<i4"):
        nonlocal buffer
        arr=np.frombuffer(buffer,dtype=kind,count=int(np.prod(shape))).reshape(shape)
        buffer=buffer[arr.nbytes:]
        return arr

    calls=0
    rows=[]
    for row in lock["rows"]:
        a,b=consume((2,4,N,25))
        individual=consume((4,N,25,12))
        check(np.array_equal(individual.sum(axis=3),a))
        actions=consume((16,N),"u1")
        derived=np.zeros_like(actions)
        counts=[0]*4
        revisions=[0]*4
        twice=0
        for i in range(N):
            samples=[]
            for l,h in ((0,24),(4,20)):
                stats=[]
                for g in range(4):
                    ys=[int(x) for x in individual[g,i,h]-individual[g,i,l]]
                    A=sum(ys)
                    B=int(b[g,i,h]-b[g,i,l])
                    w=sum((u-v)**2 for j,u in enumerate(ys) for v in ys[:j])
                    stats.append((min(ys),max(ys),A,B,w))
                samples.append(stats)
            center=(a[:,i]+b[:,i]).tolist()
            def factor(g,stop,items):
                nonlocal calls
                n=stop+1
                s=sum(v[4] for v in items[:n])
                label=int(s>=n*CUTOFF)
                result=[]
                for low,high,A,B,_ in items[:g+1]:
                    packed=op(paired(low+WIDTH,high+WIDTH),paired(A+OFFSET,B+OFFSET),(n<<48)+s)
                    calls+=1
                    tag,score=divmod(packed,2**32)
                    score-=6*OFFSET
                    check(tag==label and score==(24*(low+high)+2*B if label else 3*(A+B)))
                    result.append(score)
                w=10 if g<2 else 7 if label else 15
                return label,3*(5*g+w),(g+2)*(5*sum(result[:-1])+w*result[-1])

            tags=[]
            for g in range(4):
                base=[2*center[g][j]+sum(c[j] for c in center[:g]) for j in range(25)]
                def rank(stop):
                    if stop is None:
                        return base,None
                    (h,m,u),(k,n,v)=(factor(g,stop,z) for z in samples)
                    cols=[]
                    for x in POS:
                        for y in POS:
                            q=288*base[len(cols)]-(x+y)*(base[24]-base[0])-(x-y)*(base[20]-base[4])
                            cols.append(m*n*q+(x+y)*u*n+(x-y)*v*m)
                    return cols,(h,k)
                def choose(ranks,parent):
                    j=max(range(25),key=lambda j:(ranks[j],j==parent,-j))
                    return j if b[g,i,j]>b[g,i,parent] else parent
                after,tag=rank(max(0,g-1))
                tags.append(tag)
                counts[g]+=sum(tag)
                revisions[g]+=int(g>0 and tags[g-1]!=tag)
                derived[g,i]=choose(after,12 if not g else derived[g-1,i])
                if g>=2:
                    alternate=rank(g-2)[0]
                    for j,p in enumerate((derived[g-2,i],derived[g-1,i])):
                        t=4+6*(g-2)+3*j
                        derived[t:t+3,i]=[choose(r,p) for r in (alternate,after,base)]
            twice+=int(tags[1]!=tags[2] and tags[2]!=tags[3])
        check(np.array_equal(actions,derived))
        check(counts==row["highCounts"] and revisions==row["changed"] and twice==row["twice"])
        rows.append(dict(seed=row["seed"],primary_and_swaps=sha256(derived.tobytes()).hexdigest()))
    check(len(buffer)==0)
    return dict(calls=calls,boundary_accept=accepted,boundary_reject=rejected,rows=rows,
                actions=N*4*len(rows),swaps=N*12*len(rows),inputs=sha256(all_data).hexdigest())


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
