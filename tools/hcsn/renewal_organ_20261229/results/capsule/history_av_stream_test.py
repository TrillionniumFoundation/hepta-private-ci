"""Finite horizon minima, transition witnesses and causal HIA prefix verification."""
from pathlib import Path
import sys,os,hashlib,json,runpy,subprocess,tempfile,itertools,random
os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np
P=Path(__file__).resolve().parent
def need(ok):
    if not ok:raise ValueError("stream proof")
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(name,h):
    f=P/name
    need(f.is_file()and not f.is_symlink()and sha(f.read_bytes())==h)
    return f
meta=json.loads(pin("history_av_stream_hia.json","df0f1b9be8f6b5b1748654fbe4574dba5b195d5f7172f01441d2934237e12cc1").read_bytes())
core=runpy.run_path(str(pin("history_av_stream_hia.py",meta["builder"])))
W=core["W"]
SLOTS=core["SLOTS"]
FULL=core["MASK"]
PAIRS=list(itertools.combinations(range(9),2))
def bounds(prefix):
    n=min(len(prefix)-8,33)
    return [min((sum(prefix[i+k]!=prefix[j+k]for k in range(t)),i,j)for i,j in PAIRS)
            for t in range(n+1)]

def independent17():
    # Population table calculated once by binary digit counts, no use of C's popcount.
    tab=np.array([bin(v).count("1")for v in range(1<<17)],dtype=np.uint8)
    alive=np.zeros(37,np.int64)
    for i in range(64):
        a=np.arange(i<<18,(i+1)<<18,dtype=np.uint32)*2
        alive[0]+=len(a)
        for k,(r,s)in enumerate(PAIRS,1):
            if not a.size:break
            a=a[tab[((a>>r)^(a>>s))&131071]>=9]
            alive[k]+=len(a)
    need(alive[0]==1<<24 and alive[-1]==0)
    return alive.tolist()

def search():
    c=pin("history_av_stream_bound.c","a78956b5bf314024cbba1d69ec62d8fa883701210b9bd5960fdc1bbc09149776")
    flags=["/usr/bin/cc","-std=c11","-O3","-mpopcnt","-Wall","-Werror"]
    with tempfile.TemporaryDirectory()as t:
        exe=Path(t)/"search"
        subprocess.run(flags+[str(c),"-o",str(exe)],check=True)
        data=subprocess.check_output([str(exe)])
    lines=data.decode("ascii").splitlines()
    need(lines[-2:]==["early 0 0","sizes 359 0 25 65536000 140"])
    candidates=set()
    chosen=[]
    times={}
    witness=None
    for item in lines[:-2]:
        code,*release=map(int,item.split())
        need(0<code<1<<41 and code%2==0)
        candidates.add(code)
        seq=format(code,"041b")[::-1]
        facts=bounds(seq)
        need([next(t for t,(b,i,j)in enumerate(facts)if b>=r)for r in range(1,19)]==release)
        k=release[8]
        times[k]=times.get(k,0)+1
        if k==18:
            chosen.append(code)
            witness=release
    need(len(candidates)==140 and chosen==[W])
    return dict(source=sha(c.read_bytes()),flags=flags,sizes=lines[-2:],by_clean_release=times,
                output=sha(data),prefixes=independent17(),distance_release=witness)

def feasible(raw,known,n):
    valid=known&((1<<n)-1)
    missing=n-valid.bit_count()
    return [i for i,w in enumerate(SLOTS)if 2*((raw^w)&valid).bit_count()+missing<=17]
def release(m,i,raw,known):
    first=None
    for t in range(34):
        valid=feasible(raw,known,t)
        need(i in valid)
        y=m.sensor(raw,known,t)
        h=(1<<t)-1
        # Replace even the unseen suffix by its complement without changing any answer.
        need(m.sensor(raw^(FULL^h),known^(FULL^h),t)==y)
        need(y==((1<<(8-i)) if len(valid)==1 else 0))
        if y:
            if first is None:first=t
        else:need(first is None)
    need(first is not None)
    return first

def witnesses(m):
    bounds33=bounds(core["pilot"])
    cases=[]
    for cost in range(18):
        n=next(t for t,(b,i,j)in enumerate(bounds33)if 2*b-cost>=18)
        b,i,j=bounds33[n-1]
        target=max(0,2*b-17)
        need(target<=cost)
        bits=[1<<p for p in range(n-1)if (SLOTS[i]^SLOTS[j])>>p&1]
        f,e=divmod(target,2)
        raw=SLOTS[i]^sum(bits[:f])
        known=FULL^sum(bits[f:f+e])
        need({i,j}<=set(feasible(raw,known,n-1)))
        need(release(m,i,raw,known)==n)
        cases.append(dict(budget=cost,release=n,first=i,alternative=j,
                     at_previous=b,flips=f,erasures=e,word=raw,known=known))
    return cases
def verify(m,cases):
    seed=6157839
    rng=random.Random(seed)
    summary=[]
    count=0
    for cost in range(18):
        times=[0]*34
        for i,s in enumerate(SLOTS):
            for f in range(cost//2+1):
                e=cost-2*f
                for _ in range(16):
                    permutation=rng.sample(range(33),33)
                    deltas=sum(1<<j for j in permutation[:f])
                    valid=FULL^sum(1<<j for j in permutation[f:f+e])
                    obs=((s^deltas)&valid)|(rng.getrandbits(33)&(FULL^valid))
                    k=release(m,i,obs,valid)
                    need(k<=cases[cost]["release"])
                    count+=1
                    times[k]+=1
        summary.append(times)
    no_errors=[]
    for i,s in enumerate(SLOTS):
        k=release(m,i,s,FULL)
        need(k==next(t for t in range(34)if min(((s^q)&((1<<t)-1)).bit_count()for q in SLOTS if q!=s)>=9))
        no_errors.append(k)
    need(max(no_errors)==18)
    partial=0
    for a in range(9):
        for j in range(3):
            for x in itertools.product((0,1,1<<20,2<<20),repeat=3):
                y=m.partial(1<<a,j,*x)
                need(y==(x[a%3]if a//3==j else 0))
                partial+=1
    # The live set may vanish after an invalid pulse train. No permanence claim beyond the bound.
    s=SLOTS[0]
    first=no_errors[0]
    raw=s^sum(1<<k for k in range(first,first+9))
    need(m.sensor(raw,FULL,first)==256 and m.sensor(raw,FULL,33)!=256)
    example=dict(raw=raw,first=first,later=m.sensor(raw,FULL,33))
    return dict(seed=seed,examples=count,by_budget_and_tick=summary,clean=no_errors,
                prefix_invocations=68*(count+len(cases)+len(no_errors)),outside=example,partial=partial)
def main(lib,out):
    m=core["load"](lib,meta)
    scan=search()
    print(scan["by_clean_release"],flush=True)
    cases=witnesses(m)
    tests=verify(m,cases)
    print(tests["clean"],tests["examples"],tests["outside"],flush=True)
    core["base"]["base"]["clock"].emit(out,dict(scan=scan,deadline=cases,tests=tests,
                artifact=meta["artifact_sha256"],source=sha(Path(__file__).read_bytes())))
if __name__=="__main__":main(*map(Path,sys.argv[1:]))
