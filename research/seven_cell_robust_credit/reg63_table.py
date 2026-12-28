"""Compile paid-stop states from grouped likelihoods, with the released policy digest as a constraint."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from lineage_source import check,digest,wire
from reg59_trial import Q,M,model,nearest,load

ROOT=Path(__file__).resolve().parent
HORIZON=64


def policies(upper,table):
    # Prices are common. Stop values are normalized by probability of the prefix.
    levels={}
    decision={}
    for n in reversed(range(HORIZON+1)):
        here={}
        for i in range(n+1):
            for j in range(n+1-i):
                k=n-i-j
                d,s=50**i*18**j*60**k,56**i*24**j*48**k
                p=nearest(M*((16-upper)*d+upper*s),16*(d+s))
                value=table(p,d,s,upper)*128**(64-n)
                flags=[]
                row=[]
                if n<HORIZON:
                    options=[levels[i+1,j],levels[i,j+1],levels[i,j]]
                for ix in range(5):
                    spend=value
                    if n<HORIZON:
                        cost=3*(d+s)*16*56*Q**2*128**(65-n)//(2**(15+ix))
                        spend=sum(child[ix] for child in options)+cost
                    flags.append(int(spend<value))
                    row.append(min(value,spend))
                here[i,j]=row
                decision[n,i,j]=flags
        levels=here
    return decision


def compile_table(folder):
    saved=(ROOT/"reg62_robust.json").read_bytes()
    check(sha256(saved).hexdigest()=="350dd3e7a00edc598f85b38c69d047c538fbced4cb7463ca3d5e88b26295733e")
    records=json.loads(saved)["cases"]
    check([x["p16"] for x in records]==[0,1,2,4,8])
    owners,step,read=load(folder)
    check(owners)
    rows=model()
    payload=bytearray()
    stats=[]
    for ref in records:
        def risk(p,d,s,h):
            v=0
            for key,(a,b,x,y) in enumerate(rows):
                q=read(step(p,key),key)
                check(q<=Q)
                la=(Q-q)**2
                lb=q*q
                left=a*(x*la+(56-x)*lb)
                right=b*(y*la+(56-y)*lb)
                v+=(16-h)*(d*left+s*right)+h*(s*left+d*right)
            return v
        rules=policies(ref["p16"],risk)
        check(digest([[*k,v] for k,v in sorted(rules.items())])==ref["hia"]==ref["direct"])
        count=[0]*5
        active=[0]*5
        spans=[0]*5
        for n in range(HORIZON+1):
            for i in range(n+1):
                for price in range(5):
                    seq=[j for j in range(n-i+1) if rules[n,i,j][price]]
                    count[price]+=len(seq)
                    if seq:
                        active[price]+=1
                        holes=seq[-1]-seq[0]+1-len(seq)
                        spans[price]+=holes
                        payload.extend((seq[0],seq[-1]))
                    else:
                        payload.extend((65,65))
        stats.append(dict(p16=ref["p16"],continue_count=count,active=active,holes=spans))
    check(len(payload)==107250 and all(not any(s['holes']) for s in stats))
    packed=base64.b64encode(zlib.compress(payload,9)).decode("ascii")
    return dict(stats=stats,bytes=len(payload),sha256=sha256(payload).hexdigest(),data=packed)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(compile_table(Path(sys.argv[1]))))
