"""Rebuild all validation acquisitions with raw integer moments. No HIA or C inputs."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import math
import struct
import sys

from quarter_prepare import HERE,check,digest,pin,put,read_history

LOCK="4a6cd74f6946dc4664dfc6160e55626959214b879aaa51737f9166906f532119"


def states(prefix):
    n=len(prefix)+1
    a=n//4
    size=sum((prefix[j+1]-prefix[j])**2 for j in range(a)) or a*10**12
    def pair(t):
        def risk(x):
            return min(1024,256*a*(prefix[t+1]-x)**2//size)
        return risk(prefix[t-1])-risk(prefix[t])-64
    b=n-a-2
    local=[[pair(t) for t in range(a+1,b-1) if t%4==i] for i in range(4)]
    mean=F(sum(map(sum,local)),sum(map(len,local)))
    for r,z in enumerate(local):
        qs=[(sum(z)+j*mean)/(len(z)+j) for j in (0,1,2,4,8,16,32,64)]+[mean]
        rewards=[pair(t) for t in range(b,n-2) if t%4==r]
        yield qs,rewards


def run(folder,model,dest):
    lock=json.loads((HERE/"quarter_lock.json").read_bytes())
    check(digest(HERE/"quarter_lock.json")==LOCK,"lock")
    raw=(model/"bins.bin").read_bytes()
    check(pin(raw)==lock["summary"],"aggregates")
    groups=lock["groups"]
    gains=[[0]*2049 for _ in range(9)]
    counts=[[0]*2049 for _ in range(9)]
    events=sha256()
    a=b=0
    for i,history in enumerate(read_history(folder,lock["history"])):
        if i%3000==0:
            bins=[[0]*2049 for _ in range(9)]
            flags=groups[i//3000]["current"]
        def takes(point):
            j,t=point
            return int(q[j]>t)
        for r,(q,labels) in enumerate(states(history)):
            v=sum(labels)
            a+=len(labels)
            b+=1
            cuts=[math.ceil(s)+1088 for s in q]
            for j,cut in enumerate(cuts):
                bins[j][cut]+=v
                gains[j][cut]+=v
                counts[j][cut]+=len(labels)
            order=[0,1,int(q[8]>0),int(q[0]>0),int(q[3]>0),int(q[8]>-F(1096,21)),
                   takes(flags["threshold"]),takes(flags["strength"]),takes(flags["inherited"])]
            events.update(struct.pack("<9Hi9B",*cuts,v,*order))
        if (i+1)%3000==0:
            n=9*2049*4
            test=struct.pack("<18441i",*(v for arr in bins for v in arr))
            start=i//3000*n
            check(test==raw[start:start+n],"bin agreement")
    check(events.hexdigest()==lock["marks"] and a==lock["validation"],"all orders")
    check(all(sum(arr)==a for arr in counts),"same exposures")
    # Compressed global histograms for an accelerator replay. No serials
    # or observations. Each fee is applied to a fixed purchase boundary.
    result=b"".join(struct.pack("<iH",v,c) for p,h in zip(gains,counts,strict=True) for v,c in zip(p,h,strict=True))
    put(dest,result)
    return dict(inputs=pin(result),series_phases=b,events=a,receipts=events.hexdigest(),
                max_bin=max(map(max,counts)),lock=LOCK,source=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
