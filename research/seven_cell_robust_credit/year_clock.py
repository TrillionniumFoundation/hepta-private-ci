"""Independent scalar walk: publish each value in order, then reconstruct all feature records."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys
from sense_prepare import HERE,check,digest
from year_data import ROW,START,TOTAL


def read_past(path):
    with path.open("rb") as source:
        for i in range(1,TOTAL+1):
            number,n,s = START.unpack(source.read(START.size))
            vals = struct.unpack("<"+str(n)+"q",source.read(n*8))
            check(number==i and n>=13 and s==max(1,sorted(abs(v-u) for u,v in zip(vals[:3],vals[1:4]))[1]),"header")
            yield number,vals,s
        check(not source.read(1),"trailing row")


def quant(x,s):
    u,r = divmod(16*abs(x),s)
    return min(128,u+int(2*r>=s))


def outcome(a,b,c,s):
    old,new = [min(1024,quant(c-x,s)**2>>2) for x in (a,b)]
    return old,new,old-new-64


def snapshots(values,s):
    history = []
    slow = []
    fast = []
    last = [1088]*4
    differences = [128]*15
    for j,value in enumerate(values):
        if history:
            x = value-history[-1]
            differences = [128+(1 if x>=0 else -1)*quant(x,s)]+differences[:-1]
        history.append(value)
        if j>=5:
            a,b,d = outcome(*history[-3:],s)
            signal = [a,b,d+1088,2048*int(d>0)]
            last = [d+1088]+last[:-1]
            if not slow:
                fast,slow = signal[:],signal[:]
            else:
                fast = [(u+v)>>1 for u,v in zip(fast,signal,strict=True)]
                slow = [u+((v-u)>>3) for u,v in zip(slow,signal,strict=True)]
        if j>=3:
            yield j+1,differences+last+(fast+slow if slow else [0,0,1088,1024]*2)


def check_train(path):
    count = Counter()
    totals = Counter()
    spec = json.loads((HERE/"year_data.json").read_bytes())
    for k,v in spec["files"].items():
        check(digest(path/k)==v,"source")
    with (path/"A").open("rb") as a,(path/"B").open("rb") as b:
        for i,x,s in read_past(path/"past"):
            n = len(x)
            for t,actions in snapshots(x,s):
                if t>=n-1 or t==n-6:
                    continue
                part = "A" if t<n-6 else "B"
                f = a if part=="A" else b
                row = ROW.unpack(f.read(ROW.size))
                g = outcome(*x[t-1:t+2],s)[2]
                check(row==(i,t,g,n,*actions),"clock or credit")
                count[part]+=1
                totals[part]+=g
        check(not a.read(1) and not b.read(1),"coverage")
    return dict(data=digest(HERE/"year_data.json"),code=digest(Path(__file__)),counts=dict(count),
                all_paid=dict(totals))


if __name__=="__main__":
    print(json.dumps(check_train(Path(sys.argv[1])),sort_keys=True,indent=2))
