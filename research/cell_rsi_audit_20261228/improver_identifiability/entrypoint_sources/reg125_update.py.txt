"""Integer expert votes and sequential inheritance. L is the only input that modifies counters."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json,os,random,sys
from lineage_arithmetic import sealed_load
from lineage_source import wire,check,digest

UNIT=1<<20
RADIX=1<<21
BAD=2**64-1
RATES=(64,8,2)
ADAPT=("carry","reset_rate","reset_experts","reset_both","misaligned")
FIXED=("slow","medium","fast","uniform")
PIN="354433be0ceb5603fbeab674ae68575f5c985a6c36fad6df205339bc087ac30f"


def native(folder):
    doc=(folder/"manifest.json").read_bytes()
    check(sha256(doc).hexdigest()==PIN and doc==Path("reg125_native.json").read_bytes())
    item=json.loads(doc)["artifacts"]["maskmass"]
    check(item["source_sha256"]==sha256(Path("maskmass.hepta").read_bytes()).hexdigest())
    owned=[]
    fn=sealed_load(folder/"maskmass.so",item,owned,{"maskmass":5})["maskmass"]
    return owned,fn


def scale(counts,den):
    check(den in RATES and len(counts) in (3,8))
    lo,hi=min(counts),max(counts)
    check(0<=lo<=hi<=1088)
    mass=[(den-1)**(k-lo)*den**(hi-k) for k in counts]
    total=sum(mass)
    div=[divmod(x*UNIT,total) for x in mass]
    result=[u for u,r in div]
    rest=UNIT-sum(result)
    check(0<=rest<len(counts))
    for i in sorted(range(len(div)),key=lambda j:(-div[j][1],j))[:rest]:
        result[i]+=1
    check(sum(result)==UNIT and all(abs(s*total-x*UNIT)<total for s,x in zip(result,mass,strict=True)))
    return result


def pack(weights):
    arr=list(weights)+[0]*(8-len(weights))
    check(len(weights) in (3,8) and min(arr)>=0 and sum(arr)==UNIT)
    return tuple(arr[i]+RADIX*arr[i+1] for i in (0,2,4,6))


def vote(fn,w,mask):
    check(0<=mask<2**len(w))
    yes=sum(a for i,a in enumerate(w) if mask&(1<<i))
    take=int(yes>UNIT//2)
    if fn is not None:
        code=fn(*pack(w),mask)
        check(code==2*yes+take)
        return code&1
    return take


def maskof(values):
    check(all(v in (0,1) for v in values))
    return sum(bit<<i for i,bit in enumerate(values))


def right(seq,k):
    return seq[-k:]+seq[:-k]


def initial(prior,kind,g):
    check(kind in ADAPT and 1<=g<=8)
    m,h=prior
    check(len(m)==8 and len(h)==3)
    m=list(m)
    h=list(h)
    if kind in ("reset_rate","reset_both"):
        h=[0]*3
    if kind in ("reset_experts","reset_both"):
        m=[0]*8
    if kind=="misaligned":
        m=right(m,1+(5*g+2)%7)
        h=right(h,1+g%2)
    return [m,h]


def weights(m,h):
    return [scale(m,q) for q in RATES],scale(h,8)


def predict(fn,params,mask):
    w,v=params
    inner=[vote(fn,a,mask) for a in w]
    return inner,vote(fn,v,maskof(inner))


def learn(fn,prior,kind,g,stream):
    m,h=initial(prior,kind,g)
    tape=sha256()
    errors=0
    for j,mask,z in stream:
        inner,choice=predict(fn,weights(m,h),mask)
        check(z in (0,1))
        tape.update(wire([j,mask,inner,choice,z]))
        errors+=int(choice!=z)
        m=[u+int((mask>>i&1)!=z) for i,u in enumerate(m)]
        h=[u+int(b!=z) for b,u in zip(inner,h,strict=True)]
    return dict(counts=[m,h],weights=weights(m,h),loss=errors,trace=tape.hexdigest())


def compile_table(fn,models):
    uniform=[UNIT//8]*8
    routes={k:[] for k in ADAPT+FIXED}
    for mask in range(256):
        for kind in ADAPT:
            inner,choice=predict(fn,models[kind]["weights"],mask)
            routes[kind].append(choice)
            if kind=="carry":
                for rate,b in zip(FIXED[:3],inner,strict=True):
                    routes[rate].append(b)
        routes["uniform"].append(vote(fn,uniform,mask))
    return {k:"".join(map(str,v)) for k,v in routes.items()}


def test(fn):
    from fractions import Fraction
    rng=random.Random(125)
    calls=invalid=checks=0
    tape=sha256()
    masses=[[UNIT//8]*8,[UNIT//2]*2+[0]*6]
    for i in range(8):
        masses.append([UNIT*int(i==j) for j in range(8)])
    for n,den in product((3,8),RATES):
        for _ in range(24):
            v=[rng.randrange(1089) for _ in range(n)]
            got=scale(v,den)
            exact=[Fraction(den-1,den)**k for k in v]
            z=sum(exact)
            ranked=sorted(range(n),key=lambda i:(-(UNIT*exact[i]/z%1),i))
            floor=[int(UNIT*x/z) for x in exact]
            for i in ranked[:UNIT-sum(floor)]:
                floor[i]+=1
            check(got==floor)
            checks+=1
            masses.append(got)
    for w in masses:
        for mask in range(2**len(w)):
            outcome=vote(fn,w,mask)
            tape.update(bytes([outcome]))
            calls+=1
    for i,value in product(range(5),(0,1,255,256,UNIT-1,UNIT,UNIT+1,RADIX,BAD)):
        a=[0,0,0,0,0]
        a[i]=value
        if i<4 and value==UNIT:
            continue
        check(fn(*a)==BAD)
        invalid+=1
    for v in (256,257,2**32,2**63,BAD):
        check(fn(UNIT,0,0,0,v)==BAD)
        invalid+=1
    check(fn(BAD,BAD,BAD,BAD,BAD)==BAD)
    invalid+=1
    cells={kind:[[0]*8,[0]*3] for kind in ADAPT}
    for g in range(1,9):
        stream=[(i,rng.randrange(256),rng.randrange(2)) for i in range(136)]
        models={kind:learn(fn,cells[kind],kind,g,stream) for kind in ADAPT}
        tables=compile_table(fn,models)
        check(models=={kind:learn(None,cells[kind],kind,g,stream) for kind in ADAPT})
        check(tables==compile_table(None,models))
        cells={kind:o["counts"] for kind,o in models.items()}
        tape.update(wire([models,tables]))
    return dict(rational=checks,mask_cases=calls,invalid=invalid,transitions=1088*len(ADAPT),
                tables=8*len(tables),digest=tape.hexdigest())


if __name__=="__main__":
    owned,fn=native(Path(sys.argv[1]))
    try:
        sys.stdout.buffer.write(wire(test(fn)))
    finally:
        for fd in owned:
            os.close(fd)
