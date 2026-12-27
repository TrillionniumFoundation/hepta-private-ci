"""Check two-state HIA transitions, coefficient rounding, and boundary rejects."""
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import random
import sys

from artifact_set import sealed_load
from pair_minimax import fit,require

HERE = Path(__file__).resolve().parent
BASE = 1<<32
BAD = (1<<64)-1


def exact(state,values,n):
    x,y = state
    p,t,r,z,w = values
    q = 1<<n
    return ((p*x+t*y+r*q+q//2)//q,(z*y+w*q+q//2)//q)


def pack(p):
    x,y=p
    require(0<=x<BASE and 0<=y<BASE)
    return x*BASE+y


def invoke(fn,state,c):
    return fn(pack(state),pack(c[:2]),pack(c[2:4]),c[4])


def prepare(drive,time):
    # Scalar preparation from frozen channels. No stored target is used here.
    x = .825-drive
    t = max(0.,x)
    z,a = math.exp(-t),-math.expm1(-t)
    call = a*a*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(t*math.exp(-4*t)-a)
    put = (1+3*t)*math.exp(-3*t)
    hit = (.625+.5*t)*math.exp(-2*t) if x>=0 else 1-.375*math.exp(2*x)
    call,put,hit = [min(1.,max(0.,v)) for v in (call,put,hit)]
    s = 1/(1+math.exp(-time)) if time>=0 else math.exp(time)/(1+math.exp(time))
    dt = .05+.95*s
    lam = .5+hit
    eq = .5/lam
    db = math.exp(-.75*dt)
    da = math.exp(-lam*dt)
    gap = lam-.75
    integral = dt*db if abs(gap)<1e-12 else db*(-math.expm1(-gap*dt))/gap
    g = .75*.25*hit*integral
    rb = -math.expm1(-.75*dt)*(3*call+9*put+4*eq*hit)/16-g*eq
    return db,g,rb,da,-math.expm1(-lam*dt)*eq


def row_check():
    # Exhaust all minimax options in a wider cube on small dyadic rows.
    total = 0
    for n,slopes in product((24,31),(1,2)):
        q = 1<<n
        for center in (0,q//5):
            for parts in product((0,.25,.5,.75),repeat=slopes+1):
                row=tuple((center+x)/q for x in parts)
                joint,_=fit(row,n)
                def error(coef):
                    gaps=[q*x-y for x,y in zip(row,coef,strict=True)]
                    return max(abs(gaps[-1]+sum(a*b for a,b in zip(gaps[:-1],v,strict=True)))
                               for v in product((0,1),repeat=slopes))
                values=product(range(max(0,center-2),center+4),repeat=slopes+1)
                require((error(joint),joint)==min((error(y),y) for y in values))
                total += 1
    return total


def grids(fn,n):
    q = 1<<n
    cap = q*122//125
    cases = invalid = 0
    def test(state,row):
        nonlocal cases,invalid
        d,g,r,h,j = row
        actual = invoke(fn,state,row)
        ok = max(state)<=q and d+g<=cap and h<=cap and d+g+r<=q and h+j<=q
        require(actual==(pack(exact(state,row,n)) if ok else BAD))
        cases += 1
        invalid += int(not ok)
    normal = [q,q,q//2,q//4,q//4,cap,q-cap]
    for i,j in product(range(7),range(7)):
        for x,y in product((0,1,cap,cap+1,q-1,q,q+1,BASE-1),repeat=2):
            vals = normal.copy()
            vals[i],vals[j]=x,y
            test(vals[:2],vals[2:])
    for u in (BASE,BASE+q,BAD):
        test([0,0],(0,0,0,0,u))
    rng=random.Random(4322087)
    for _ in range(8192):
        d=rng.randrange(cap+1)
        g=rng.randrange(cap+1-d)
        h=rng.randrange(cap+1)
        r=rng.randrange(q-d-g+1)
        j=rng.randrange(q-h+1)
        test((rng.randrange(q+1),rng.randrange(q+1)),(d,g,r,h,j))
    # One exactly representable binary32 overshoot. No implicit repair.
    example=(.75,.25+2.**-25)
    original=tuple(math.floor(y*q) for y in example)
    naive=invoke(fn,(q,q),(0,0,0,*original))
    require((naive==BAD)==(n==31))
    adjusted,detail=fit(example,n,f32=True)
    test((q,q),(0,0,0,*adjusted))
    return dict(cases=cases,rejects=invalid,overbox=detail,raw_refused=naive==BAD,revised=adjusted)


def replay(traces,n,fn,optimal):
    q = 1<<n
    cache = {}
    h = sha256()
    peak = [0.,0.]
    squared = [0.,0.]
    improved = 0
    bound = [0.,0.]
    worst = 0.
    steps = 0
    mismatch = 0
    for trace in traces:
        state = tuple(int(u*q) for u in trace["initial"])
        for d,t,old_b,old_a,real_b,real_a,ode_b,ode_a in trace["steps"]:
            if (d,t) not in cache:
                c = prepare(d,t)
                pairs = [fit(v,n) for v in (c[:3],c[3:])]
                floor = tuple(int(x*q) for x in c)
                best = pairs[0][0]+pairs[1][0]
                cache[d,t] = (best if optimal else floor,[p[1] for p in pairs])
            row,info = cache[d,t]
            for k,m in enumerate(info):
                improved += int(m["improved"])
                bound[k] = max(bound[k],m["loss" if optimal else "start"])
                require(not m["clipped"])
            code = invoke(fn,state,row)
            nxt = divmod(code,BASE)
            require(nxt==exact(state,row,n) and max(nxt)<=q)
            if n==24:
                mismatch += int((old_b,old_a)!=nxt)
            h.update(code.to_bytes(8,"little"))
            for k,(f,g) in enumerate(((real_b,ode_b),(real_a,ode_a))):
                gap = abs(nxt[k]/q-f)
                worst=max(worst,abs(f-g))
                peak[k] = max(peak[k],gap)
                squared[k] += gap*gap
            steps += 1
            state = nxt
    require(steps==6144 and worst<3e-11)
    if not optimal and n==24:
        require(mismatch==0)
    require(max(peak)<3.5/(1-122/125)/q)
    return dict(steps=steps,distinct_preparations=len(cache),max_abs=peak,
                rms=[math.sqrt(s/steps) for s in squared],worst_box_error_in_words=bound,
                improved_row_occurrences=improved,mismatch_archive=mismatch if n==24 else None,
                digest=h.hexdigest(),max_ode_difference=worst)


def main(folder,archive):
    raw=archive.read_bytes()
    require(sha256(raw).hexdigest()=="26327a1e89b56620bd27d52ee9f509b1caf18902cf7165421238b74c86c5bc5b")
    traces=json.loads(raw)
    require(len(traces)==12 and all(len(t["steps"])==512 for t in traces))
    pinned=(HERE/"pair_renew.json").read_bytes()
    require(pinned==(folder/"manifest.json").read_bytes())
    item=json.loads(pinned)["artifacts"]["pair_renew"]
    require(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
    owned=[]
    fns=sealed_load(folder/"pair_renew.so",item,owned,{"renew24":4,"renew31":4})
    result={"enumerations":row_check()}
    for n in 24,31:
        fn=fns["renew"+str(n)]
        result[n]=dict(grids=grids(fn,n),original=replay(traces,n,fn,False),
                       minimax=replay(traces,n,fn,True))
    return result


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,allow_nan=False))
