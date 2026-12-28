"""Evaluate lower bounds at 1/2 and 5493/10000 with independently implemented integer products."""
from base64 import b64decode
from fractions import Fraction
from pathlib import Path
import json,struct,sys
from reg101_cert import H,T,reconstruct,integer,read
from lineage_source import check,digest,wire


def estimate(p):
    seed,codes,weights,m=p
    n=len(m)
    check(len(codes)==n and all(k in "01234567" for k in codes))
    x=reconstruct(seed,n)
    w=list(map(integer,struct.unpack("<195f",b64decode(weights,validate=True))))
    check(all(len(r)==3 and all(type(k) is int and k>=0 for k in r) for r in m))
    mu=sum(map(sum,m))
    bias=0
    for j in range(3):
        signs=[1 if int(k)&(1<<j) else -1 for k in codes]
        for i in range(n-8):
            dot=sum(a*b for a,b in zip(x[i],w[j::3],strict=True))
            check(signs[i]*dot*2>=H*H)
        for k in range(65):
            d=sum(signs[i]*x[i][k]*m[i][j] for i in range(n))
            bias+=d*(2*T*w[3*k+j]+d)
    penalty=Fraction(bias,(T*H)**2)
    a=Fraction(mu,T)-penalty
    b=Fraction(2*5493*mu,10000*T)-penalty
    check(b>10000)
    return [a*1000//1,b*1000//1]


def run():
    data=read("reg103_solver.json")
    proof=read("reg103_proof.json")
    cases={v[0]:v for v in proof}
    check(len(proof)==len(cases))
    out={}
    for name in ("fresh","known"):
        prev=read(f"reg101_{name}.json")
        check(data[name]["prior"]==digest(prev) and len(prev)==128)
        pass_count=0
        changed={}
        rejected=0
        for a,b in zip(data[name]["rows"],prev,strict=True):
            seed,n,status,gap,norm,lower,pin=a
            check([seed,n]==[b["seed"],b["n"]])
            if status=="passed":
                check(b["status"]=="passed" and gap>=500000 and norm<=100000000)
                check(len(pin)==64 and lower<=10000000)
                pass_count+=1
            elif b["status"]=="passed":
                check(status=="open" and norm>100000000 and b["norm"]<=100000000)
                key=cases.pop(seed)
                check(len(key[1])==n)
                lo,hi=estimate(key)
                check(lo==lower)
                changed[seed]=[n,norm,b["norm"],lo,hi]
            else:
                check(b["status"]==status and lower>10000000)
                rejected+=1
        out[name]=dict(same_target=pass_count,extra=changed,refused=rejected)
    check(not cases)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
