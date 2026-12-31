"""Exact domain and p32 response constraints for the two flow-clock lags. No media inputs."""
from pathlib import Path
from collections import defaultdict
import hashlib,itertools,runpy,sys,subprocess,json,tempfile,struct
P=Path(__file__).resolve().parent
def sha(x):return hashlib.sha256(x).hexdigest()
def require(x):
    if not x:raise ValueError("crossing response")
def pin(f,h):
    require(not f.is_symlink() and f.is_file() and sha(f.read_bytes())==h)
    return f
integer=runpy.run_path(str(pin(P/"history_av_clock_int.py","f034829c24f71334e7f11fe43eb9655b5220af916d2662ed742da80c8795d1f9")))
clock=integer["clock"]
PROJECTIONS=((163,183),(61,207),(211,27))
def run(name,widths,work):
    table=[integer["coefficients"](p) for p in widths]
    data=" ".join(str(pair[0]) for t in table for row in t for pair in row[0][3:]+row[1])
    c=P/("history_av_cross_"+name+".c")
    path=work/name
    subprocess.run(["/usr/bin/cc","-std=c11","-O3","-Wall","-Werror",str(c),"-o",str(path)],check=True)
    buf=subprocess.check_output([str(path)],input=data.encode())
    code=dict(source=sha(c.read_bytes()),fields=sha(data.encode()),report=sha(buf))
    return code, [row.split() for row in buf.decode("ascii").splitlines()]

def word(k):
    out=[]
    while k>1:
        k,i=divmod(k,3)
        out.append(i-1)
    require(k==1 and 1<=len(out)<=21)
    return out[::-1]

def levels(x,lag):
    last=[]
    for j in range(lag):
        u=[v for v in x[j::lag] if v]
        require(all(a==-b for a,b in zip(u,u[1:])))
        last.append(int(u[0]<0) if u else 0)
    for v in x:last.append(last[-lag]+v)
    require(all(z in (0,1) for z in last))
    return last
def size(lag,n):
    return (1<<n)-1 if lag==1 else ((2**((n+1)//2+1)-1)*(2**(n//2+1)-1)-1)//2

def interpret(raw):
    counts={1:{},2:{}}
    stats={1:{},2:{}}
    base=integer["coefficients"](49)
    for key,l,p,*row in raw:
        lag,idx=int(l),int(p)
        if key=="C":
            n=int(row[0])
            require(n==size(lag,idx))
            counts[lag][idx]=n
        else:
            require(key=="P")
            code,*err=map(int,row)
            require(len(err)==21 and (code>0)==(sum(err)>0))
            v=dict(errors_by_length=err,total=sum(err))
            if code:
                x=word(code)
                require(len(x)==err.index(next(k for k in err if k))+1)
                w=levels(x,lag)
                alt=integer["coefficients"](idx)
                a,b=[integer["fixed"](x,p,tab)for p,tab in [(idx,alt),(49,base)]]
                require(a!=b)
                require(integer["fixed"]([-u for u in x],idx,alt)==-a)
                v.update(input=x,level=w,low=a,original=b)
            stats[lag][idx]=v
    totals=[sum(counts[lag].values())for lag in (1,2)]
    require(totals==[4194281,8378371] and all(len(m)==48 for m in stats.values()))
    minima=[min(p for p,t in row.items() if t["total"]==0) for row in stats.values()]
    require(minima==[38,40])
    return totals,minima,stats

def eligible(v):
    k=v>>21
    r=(v+1048602)&2097151
    return r<=43 and (r in (0,8,9) or r>=14)
def project(v):
    k=v>>21
    r=(v+1048602)&2097151
    return sum(1<<(((((k*a+r*b)>>(j+2))&63))+64*j)for j,(a,b)in enumerate(PROJECTIONS))

def interpolate(answers):
    # Each row selects one bit per word. A flip is the parity of the three selected entries.
    equations=[project(q)|(label<<192) for q,label in answers.items() if eligible(q)]
    width=len(equations)
    pivots=[]
    for j in range(192):
        rank=len(pivots)
        bit=1<<j
        i=next((k for k in range(rank,width)if equations[k]&bit),None)
        if i is None:continue
        equations[i],equations[rank]=equations[rank],equations[i]
        for k in range(width):
            if k!=rank and equations[k]&bit:equations[k]^=equations[rank]
        pivots.append(j)
    rank=len(pivots)
    require(not any(equations[rank:]))
    coeff=sum(((line>>192)&1)<<p for p,line in zip(pivots,equations))
    require(all(label==(int(eligible(q))&((project(q)&coeff).bit_count()&1))for q,label in answers.items()))
    return width,rank,coeff

def projection(raw):
    rows=[]
    counts={}
    b=integer["coefficients"](32)
    a=integer["coefficients"](49)
    labels={}
    for tag,*row in raw:
        lag,k,v,y,z=map(int,row) if tag=="R" else (*map(int,row),0)
        if tag=="S":
            require(v==lag*(1<<k))
            counts[lag,k]=y
            continue
        require(tag=="R")
        x=word(k)
        levels(x,lag)
        f,g=map(lambda t:t[-1],[list(integer["integer_run"](x,32,b)),list(integer["integer_run"](x,49,a))])
        u=abs(8*(f[1]-f[0])+6*(f[3]-f[2])+3*(f[5]-f[4]))
        require(u==v and abs(integer["head"](f,32))==y and abs(integer["head"](g,49))==z)
        require(z in (v>>21,(v>>21)+1) and labels.setdefault(v,int(y!=z))==int(y!=z))
        rows.append((lag,k,v,y,z))
    require(len(counts)==42)
    require(sum(counts.values())==sum(y!=z for _,_,_,y,z in rows))
    width,rank,coeff=interpolate(labels)
    compact=integer["blob"](32)+bytes(itertools.chain.from_iterable(PROJECTIONS))+coeff.to_bytes(24,"little")
    return dict(entries=len(rows),magnitudes=len(labels),flips=sum(labels.values()),
             nonzero_rows=width,rank=rank,span=192,coefficient_bits=coeff.bit_count(),
             patch=coeff.to_bytes(24,"little").hex(),fields=compact.hex(),
             bytes=len(compact),weights_sha256=sha(compact),lengths=[counts[i,k] for i in (1,2) for k in range(1,22)])

def run_both(out):
    with tempfile.TemporaryDirectory() as root:
        info,raw=run("precision",range(1,50),Path(root))
        totals,minima,stats=interpret(raw)
        cover,aux=run("cover",(32,49),Path(root))
        z=projection(aux)
        print("coverage",totals,minima,z["nonzero_rows"],z["rank"],flush=True)
        clock.emit(out,dict(totals=totals,minima=minima,precision=stats,summary=z,
                   first=info,second=cover,source=sha(Path(__file__).read_bytes())))
if __name__=="__main__":
    run_both(Path(sys.argv[1]))
