"""Device-side transformation and certified rounding. Runs with the Python standard library."""
from hashlib import sha256
from math import isfinite,sqrt
from pathlib import Path
from struct import pack,unpack,unpack_from
from subprocess import PIPE,Popen,run
from time import perf_counter_ns

D,M,Q,L = 95,53,4096,1000
MU = M*Q*Q*L
BITS,FINAL = 80,36
SHIFT = 1<<(BITS-FINAL)
NSTAT = D*(D+1)//2+D
FLAGS = ("-O3","-std=c++20","-Wall","-Wextra","-Werror","-ffp-contract=off")


def check(ok):
    if not ok:
        raise ValueError("inconsistent federated method evidence")


def digest(b):
    return sha256(b).hexdigest()


def compile_worker(src,out):
    run(["g++",*FLAGS,str(src),"-o",str(out)],check=True)


def compute(exe,folder,info,k):
    entry = info["part"][k]
    table,part = folder/"table",folder/"part"
    check(table.stat().st_size==info["table"]["size"] and digest(table.read_bytes())==info["table"]["raw"])
    check(part.stat().st_size==entry["size"])
    raw = part.read_bytes()
    check(digest(raw)==entry["raw"] and unpack_from("<4sIII",raw)==(b"ROWS",k,entry["n"],entry["width"]))
    check(digest(raw[16::entry["width"]])==entry["targets"])
    del raw
    h = sha256()
    start = perf_counter_ns()
    with Popen([str(exe.resolve()),str(table),str(part)],stdout=PIPE) as proc:
        todo = entry["n"]*M*D*2
        while todo:
            v = proc.stdout.read(min(todo,1<<19))
            check(0<len(v)<=todo)
            todo -= len(v)
            h.update(v)
        numerical = proc.stdout.read(NSTAT*8+1)
        check(proc.wait()==0 and len(numerical)==NSTAT*8 and h.hexdigest()==entry["features"])
    elapsed = perf_counter_ns()-start
    return numerical,dict(rank=k,features=h.hexdigest(),stats=digest(numerical),ns=elapsed)


def decode(packet,n):
    check(len(packet)==8*NSTAT and 0<n<=50623)
    a = unpack(f"<{NSTAT}q",packet)
    check(max(map(abs,a[:-D]))<=n*M*Q*Q and max(map(abs,a[-D:]))<=n*M*Q)
    return a


def equation(stats,d):
    check(len(stats)==NSTAT and d in (D,D-10))
    a = [[0]*d for i in range(d)]
    for i in range(d):
        for j in range(i,d):
            a[i][j] = a[j][i] = M*stats[D*i-i*(i+1)//2+j]
        a[i][i] += MU
    return a,[Q*v for v in stats[-D:][:d]]


def factor(a):
    l = []
    for i,r in enumerate(a):
        o = []
        for j in range(i):
            o.append((r[j]-sum(x*y for x,y in zip(o,l[j])))/l[j][j])
        pivot = r[i]-sum(x*x for x in o)
        check(isfinite(pivot) and pivot>0)
        l.append(o+[sqrt(pivot)])
    return l


def solve(l,b):
    n = len(b)
    z = [0.0]*n
    for i in range(n):
        z[i] = (b[i]-sum(l[i][j]*z[j] for j in range(i)))/l[i][i]
    for i in reversed(range(n)):
        z[i] = (z[i]-sum(l[j][i]*z[j] for j in range(i+1,n)))/l[i][i]
    return z


def nearest(n,d):
    check(d>0)
    q,r = divmod(n,d)
    return q+int(2*r>d or (2*r==d and q&1))


def residual(a,b,z):
    return [(w<<BITS)-sum(x*y for x,y in zip(row,z,strict=True)) for w,row in zip(b,a,strict=True)]


def verify(a,b,z,mu=MU):
    q = [nearest(t,SHIFT) for t in z]
    margin = min(SHIFT//2-abs(t-v*SHIFT) for t,v in zip(z,q,strict=True))
    norm = sum(map(abs,residual(a,b,z)))
    check(margin>=0 and mu>0)
    return margin*mu>norm,q,norm,margin


def certified(a,b):
    l = factor(a)
    z = [0]*len(b)
    for k in range(5):
        r = residual(a,b,z)
        z = [x+round(y) for x,y in zip(z,solve(l,r),strict=True)]
        ok,q,norm,margin = verify(a,b,z)
        if ok:
            return q,z,dict(corrections=k,residual=str(norm),margin=margin,
                            digest=digest(pack(f"<{len(q)}q",*q)))
    raise ValueError("uncertified rounding")


def merge(packets,info,hashes):
    check(set(packets)=={0,1,2,3} and len(set(hashes))==4)
    parts = []
    for k in range(4):
        check(digest(packets[k])==hashes[k])
        parts.append(decode(packets[k],info["part"][k]["n"]))
    total = list(map(sum,zip(*parts,strict=True)))
    records,proofs = {},{}
    start = perf_counter_ns()
    for k in [-1,0,1,2,3]:
        s = total if k<0 else [v-w for v,w in zip(total,parts[k],strict=True)]
        name = "all" if k<0 else f"drop{k}"
        for d in (D,D-10):
            label = name+"_"+str(d)
            a,b = equation(s,d)
            q,z,records[label] = certified(a,b)
            proofs[label] = z
    return proofs,dict(models=records,ns=perf_counter_ns()-start)
