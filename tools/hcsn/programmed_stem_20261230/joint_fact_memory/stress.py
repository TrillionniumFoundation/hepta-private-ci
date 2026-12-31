"""Extra checks after the planned result. Do not change the frozen predictions."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from augment import Augmented,example
from driver import *
from cells import load
from grammar import parse
from predict import verify_lock
from collections import Counter

def test_grid(driver,extra):
    counts=Counter()
    changed=Counter()
    for k in range(1,8):
        ids=list(range(1,7))
        for a in ids:
            for b in ids:
                if a==b:continue
                other=[x for x in ids if x!=b]
                p=k if k<=4 else 1
                story=[(1,p,a)]+([(2,p,k)] if k>4 else [])+[(1,p,b)]
                for t in range(49):
                    events=story+[(4,k,b)]
                    s,y=driver.hia.run(events)
                    z,u=extra.run(events)
                    code=pack(events)
                    sym=driver.run("dictionary",code)[1]
                    att=driver.run("attention",code)[1]
                    need(s==z[:560] and u==sym==att and u[-1]==a)
                    need(y[-1]==(a if t<=6 else 0))
                    counts["cases"]+=1
                    counts["old_ok"]+=int(y[-1]==a)
                    counts["new_ok"]+=int(u[-1]==a)
                    changed[k]+=int(y[-1]!=u[-1])
                    story.append((1,p,other[t%5]))
    return dict(totals=dict(counts),repairs_by_slot=list(changed.values()))

def random_paths(driver,extra):
    # Bounded command-level tests. Query all 42 predecessor keys after each walk.
    import random
    rng=random.Random(17311280)
    mixes=Counter()
    for j in range(256):
        holder={}
        commands=[(1,i,1) for i in range(1,5)]
        for _ in range(60):
            x=rng.randint(5,7)
            k=holder.pop(x,rng.randint(1,4))
            if j%3==0:
                # Movements of a single carrier with three objects.
                if not holder:
                    for o in range(5,8):commands.append((2,1,o))
                holder[8]=1
                commands.append((1,1,rng.randint(1,6)))
            else:
                loc=rng.randrange(1,7)
                commands.extend([(1,k,1),(2,k,x),(1,k,loc),(1,k,1),(3,k,x)])
        probes=[(4,i,b) for i in range(1,8) for b in range(7)]
        s,y=driver.hia.run(commands+probes)
        z,u=extra.run(commands+probes)
        code=pack(commands+probes)
        sym=driver.run("dictionary",code)[1]
        att=driver.run("attention",code)[1]
        need(255 not in sym and s==z[:560] and u==sym==att and all(v==0 or v==w for v,w in zip(y,u)))
        mixes.update(commands=len(commands),questions=len(probes),paths=1,
                     previous_miss=sum(v!=w for v,w in zip(y,u)),
                     unknown=sum(t==0 for t in u[-len(probes):]))
    return dict(mixes)

def replay(driver,extra):
    batches=[];base=[];equal=0
    for i,_,source in tasks("en","test"):
        for lines in visible(source):
            events,_,_=parse(lines)
            need(len(events)==len(lines))
            state,y=driver.hia.run(events)
            plus,z=extra.run(events)
            need(state==plus[:560] and y==z)
            equal+=sum(a==4 for a,b,c in events)
            batches.append(pack(events))
            base.extend(y)
    return batches,base,equal

def overhead(path,driver,extra,w,batches,base):
    dll=Path(path)/"clocked.so"
    subprocess.run(["c++","-std=c++17","-O3","-Wall","-Wextra","-Werror",
                    "-shared","-fPIC","-ffp-contract=off","-fno-fast-math",
                    str(D/"clocked.cpp"),"-o",str(dll)],check=True)
    binary=ct.CDLL(str(dll))
    fn=binary.clocked
    I,P=ct.c_int,ct.c_void_p
    fn.argtypes=[I,P,P,P,I,P,I,P]
    fn.restype=ct.c_uint64
    b=b"".join(batches)
    n=len(b)//8
    lens=(I*len(batches))(*[len(a)//8 for a in batches])
    result=(ct.c_uint64*n)()
    controls={name:sum((driver.run(name,a)[1] for a in batches),[]) for name in NAMES[:5]}
    controls.update(hia=base,aux=base)
    arms=NAMES+("aux",)
    report={name:[] for name in arms}
    for i in range(8):
        for j in range(len(arms)):
            m=(i+j)%len(arms)
            name=arms[m]
            entry=extra.fn if name=="aux" else driver.hia.fn
            elapsed=fn(m,entry,w,b,n,lens,len(batches),result)
            need(elapsed>0 and list(result)==controls[name])
            if i:report[name].append(elapsed)
    return dict(ns=report,commands=n,stories=len(batches),
                median_ns_per_command={a:round(statistics.median(v)/n,2) for a,v in report.items()})

def execute():
    verify_lock()
    w=load()
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        driver=Driver(w,tmp)
        need(driver.hia.id==json.loads((D/"SEALED.json").read_bytes())["compiler"])
        extra=Augmented(tmp,w)
        result=dict(compiler=extra.id,pair=example(driver,extra))
        need(driver.hia.id["core"]!=extra.id["core"])
        result["grid"]=test_grid(driver,extra)
        result["paths"]=random_paths(driver,extra)
        batches,base,equal=replay(driver,extra)
        result["unchanged_en"]=equal
        bench=overhead(tmp,driver,extra,w,batches,base)
    if sys.argv[1:]==["--write"]:
        exclusive(D/"EXTRA.json",encode(result))
        exclusive(D/"KERNEL_TIMES.json",encode(bench))
    else:
        need(encode(result)==(D/"EXTRA.json").read_bytes())
    print(result,flush=True)
    print(bench["median_ns_per_command"],flush=True)
if __name__=="__main__":execute()
