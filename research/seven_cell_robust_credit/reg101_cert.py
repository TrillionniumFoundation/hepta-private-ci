"""Integer-only inequalities and elimination once the stored V6 inputs are decoded."""
from base64 import b64decode
from hashlib import sha256,shake_256
from math import gcd
from pathlib import Path
import struct,json,sys
from lineage_source import check,wire,digest

H=1<<150
T=1<<24


def integer(x):
    n,d=float(x).as_integer_ratio()
    check(H%d==0)
    return n*(H//d)


def read(file):
    return json.loads(Path(file).read_bytes())


def reconstruct(seed,n):
    data=[f"project-{seed}/entity-{sha256(f'{seed}:{i}'.encode()).hexdigest()[:12]}" for i in range(n)]
    address=[sha256(k.encode()).digest() for k in data]
    order=sorted(address[:-8])+address[-8:]
    return [[integer((r-127.5)/73.9002706355/8.) for r in shake_256(k).digest(64)]+[H] for k in order]


def dependence(g):
    # Solve A m = 0 with the last mass fixed to the absolute terminal pivot.
    check(len(g)==66)
    a=[list(r) for r in zip(*g,strict=True)]
    check(len(a)==65)
    for r in a:
        factor=gcd(*r)
        r[:]=[v//factor for v in r]
    prev=1
    for j in range(64):
        p=next(i for i in range(j,65) if a[i][j])
        a[p],a[j]=a[j],a[p]
        d=a[j][j]
        for i in range(j+1,65):
            u=a[i][j]
            for k in range(j+1,66):
                v,rem=divmod(a[i][k]*d-u*a[j][k],prev)
                check(rem==0)
                a[i][k]=v
            a[i][j]=0
        prev=d
    m=[0]*65+[abs(a[-1][-2])]
    for j in reversed(range(65)):
        value=-sum(a[j][i]*m[i] for i in range(j+1,66))
        m[j],rem=divmod(value,a[j][j])
        check(m[j]>0 and rem==0)
    check(m[-1]>0)
    divisor=gcd(*m)
    m=[v//divisor for v in m]
    for col in zip(*g,strict=True):
        check(sum(w*z for w,z in zip(m,col,strict=True))==0)
    return dict(maxbits=max(m).bit_length(),mass=digest(list(map(str,m))))


def verify(row,outcome):
    seed,codes,raw,mu=row
    n=len(codes)
    check(n==outcome["n"]==len(mu) and seed==outcome["seed"] and set(codes)<=set("01234567"))
    w=list(map(integer,struct.unpack("<195f",b64decode(raw,validate=True))))
    x=reconstruct(seed,n)
    signs=[[1 if int(c)&(1<<j) else -1 for j in range(3)] for c in codes]
    masses=cross=square=0
    for m in mu:
        check(len(m)==3 and all(type(u) is int and 0<=u<1<<53 for u in m))
    for j in range(3):
        coeff=[0]*65
        for i,(a,s,m) in enumerate(zip(x,signs,mu,strict=True)):
            if i<n-8:
                check(2*s[j]*sum(a[k]*w[3*k+j] for k in range(65))>=H*H)
            masses+=m[j]
            for k in range(65):
                coeff[k]+=a[k]*s[j]*m[j]
        cross+=sum(coeff[k]*w[3*k+j] for k in range(65))
        square+=sum(q*q for q in coeff)
    numerator=(masses*H*H-2*cross)*T-square
    units=numerator*1000//(H*T)**2
    check(units==outcome["lower"] and units>10000000)
    certs={}
    for j,ids in outcome.get("support",[]):
        check(j in range(3) and j not in certs and sorted(set(ids))==ids and ids[0]>=0 and ids[-1]<n)
        certs[j]=dependence([[v*signs[i][j] for v in x[i]] for i in ids])
    check(bool(certs)==(outcome["status"]=="dependency"))
    return dict(lower=units,dependencies=certs)


def run():
    index=read("reg101_index.json")
    records={}
    for path,pin in index.items():
        check(Path(path).name==path and path.startswith("reg101_"))
        block=read(path)
        check(digest(block)==pin)
        for item in block:
            check(item[0] not in records)
            records[item[0]]=item
    summary=read("reg101_summary.json")
    output={}
    for name,start in [("known",20259),("fresh",20387)]:
        results=read("reg101_"+name+".json")
        check(digest(results)==summary[name]["source"])
        check([z["seed"] for z in results]==list(range(start,start+128)))
        proofs={}
        passed=0
        for r in results:
            n=r["n"]
            key=r["seed"]
            if r["status"]=="passed":
                check(r["norm"]<=100000000 and r["gap"]>=500000 and r["lower"]<=10000000)
                check(r["check"][:5]==[n-8,8,n,n,n] and r["check"][-1]>=3696937 and len(r["pin"])==64)
                passed+=1
            else:
                check(r["status"] in ("bounded","dependency"))
                proofs[key]=verify(records.pop(key),r)
        deps=sum(bool(p["dependencies"]) for p in proofs.values())
        check(summary[name]["status"]==dict(passed=passed,bounded=len(proofs)-deps,dependency=deps))
        output[name]=proofs
    check(not records)
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
