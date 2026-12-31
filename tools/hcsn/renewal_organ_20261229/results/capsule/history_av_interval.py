"""16-byte fixed packets for exact 18-bin and certified approximate 24-bin order.
No media, corpus, archive or scores accessed. Synthetic controls only.
"""
import argparse, functools, hashlib, json, math, os, pathlib, random, runpy, struct
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
ROOT = pathlib.Path(__file__).resolve().parent


def check(x):
    if not x:
        raise ValueError("interval domain")


def sha(b):
    return hashlib.sha256(b).hexdigest()


path = ROOT/"history_av_ordinal.py"
check(sha(path.read_bytes())=="b9c3d08b31eb2642aae4ddbe26a64dd346eab21f8c8e12485734ce0f7459ee16")
core = runpy.run_path(str(path))
ordinal = core["ordinal"]
OFFSET = core["N"][18]
LIMIT = OFFSET+6**24
check(0<OFFSET<LIMIT<2**63)


def bucket(x,n=24,q=6):
    return (x+n-1)*q//(2*n-1)


def patterns(n,q):
    @functools.lru_cache(None)
    def dp(b,k):
        if b==q:
            return int(k==n)
        return sum(math.comb(n-k,m)*dp(b+1,k+m)
                   for m in range(n-k+1) if not m or bucket(2*k+m-n,n,q)==b)
    return dp(0,0)


def envelope(digits,q=6):
    n = len(digits)
    check(all(0<=d<q for d in digits))
    middle,low,high = [0]*n,[0]*n,[0]*n
    k = 0
    for b in range(q):
        active = [i for i,d in enumerate(digits) if d==b]
        m = len(active)
        if not m:
            continue
        # Centered midrank of a single tied group. A true bucket has this
        # same mean, and the bin is an interval of integers.
        r = 2*k+m-n
        check(bucket(r,n,q)==b)
        lo = hi = r
        # A possible first (last) group can be retained while tying all others.
        for p in range(1,m):
            a = 2*k+p-n
            c = a+m
            if bucket(a,n,q)==b==bucket(c,n,q):
                lo = min(lo,a)
                hi = max(hi,c)
        for i in active:
            middle[i],low[i],high[i] = r,lo,hi
        k += m
    check(k==n and sum(middle)==0)
    return middle,low,high


def encode24(stream,h=None):
    check(len(stream)==24 and all(type(t) in (int,float) and math.isfinite(t) for t in stream))
    level = 0
    for r in ordinal(stream):
        d = bucket(r)
        total = level*6+d
        if h:
            check(h.call("join",0,level,6,d)==total)
        level = total
    if h:
        check(h.call("join",OFFSET,level,1,0)==OFFSET+level)
    return OFFSET+level


def decode24(code,h=None):
    check(OFFSET<=code<LIMIT)
    raw = code-OFFSET
    digits = []
    for _ in range(24):
        quotient,d = divmod(raw,6)
        if h:
            check(h.call("digit",raw,0,6)==quotient)
            check(h.call("tail",raw,0,quotient,6)==d)
        digits.append(d)
        raw = quotient
    check(raw==0)
    return envelope(digits[::-1])


def pack(v,a,h=None):
    if len(v)==len(a)==18:
        return core["pack"](v,a,h)
    check(len(v)==len(a)==24)
    return struct.pack("<QQ",encode24(v,h),encode24(a,h))


def unpack(b,h=None):
    check(len(b)==16)
    v,a = struct.unpack("<QQ",b)
    if max(v,a)<OFFSET:
        return [(x,x,x) for x in core["unpack"](b,h)]
    return [decode24(v,h),decode24(a,h)]


def gap(v,w,a,b):
    return 4*sum((s-t)*(u-y) for s,t,u,y in zip(v,w,a,b,strict=True))


def diff(a,b):
    return [i-j for i,j in zip(a,b,strict=True)]


def interval(v,w):
    return diff(v[1],w[2]),diff(v[2],w[1])


def product(x,y):
    low = high = 0
    for a,b,c,d in zip(x[0],x[1],y[0],y[1],strict=True):
        corners = a*c,a*d,b*c,b*d
        low += min(corners)
        high += max(corners)
    return low,high


def linear_max(e,z):
    # Box relaxation with exactly zero total deviation within every tied bin.
    m,low,high = e
    result = 0
    for value in sorted(set(m)):
        js = [j for j,v in enumerate(m) if v==value]
        ordered = sorted(js,key=lambda j:-z[j])
        remaining = sum(value-low[j] for j in js)
        for j in ordered:
            extra = min(high[j]-low[j],remaining)
            result += z[j]*(low[j]-value+extra)
            remaining -= extra
        check(remaining==0)
    return result


def certify(first,second):
    v,a = first
    w,b = second
    dx,dy = interval(v,w),interval(a,b)
    lower,upper = product(dx,dy)
    u,t = diff(v[0],w[0]),diff(a[0],b[0])
    score = sum(i*j for i,j in zip(u,t,strict=True))
    eu,et = [diff(r,u) for r in dx],[diff(r,t) for r in dy]
    cross = product(eu,et)
    def support(s):
        return (linear_max(v,[s*r for r in t])+linear_max(w,[-s*r for r in t])+
                linear_max(a,[s*r for r in u])+linear_max(b,[-s*r for r in u]))
    l2,h2 = score-support(-1)+cross[0],score+support(1)+cross[1]
    lo,hi = max(lower,l2),min(upper,h2)
    check(lo<=score<=hi)
    return tuple(4*r for r in (score,lower,upper,lo,hi))



@functools.lru_cache(None)
def layout(m,k,b,n,levels):
    # Every sorted source bucket is an ordered path of tied groups.
    return tuple(tuple((i,2*k+i+j-n) for i in range(j)
                       if bucket(2*k+i+j-n,n,levels)==b) for j in range(1,m+1))


def objective(e,z=None,levels=6):
    # Exact support in a fixed direction, or the exact maximum squared residual.
    m,lo,hi = e
    result = k = 0
    for q in sorted(set(m)):
        js = [j for j,v in enumerate(m) if v==q]
        if lo[js[0]]!=hi[js[0]]:
            prefix = [0]
            if z is not None:
                for weight in sorted(z[j] for j in js):
                    prefix.append(prefix[-1]+weight)
            best = {0:0}
            edges = layout(len(js),k,bucket(q,len(m),levels),len(m),levels)
            for j,options in enumerate(edges,1):
                for i,val in options:
                    if i not in best:
                        continue
                    d = val-q
                    inc = (j-i)*d*d if z is None else (prefix[j]-prefix[i])*d
                    total = best[i]+inc
                    if j not in best or best[j]<total:
                        best[j] = total
            check(best[len(js)]>=0)
            result += best[len(js)]
        k += len(js)
    return result


def sharpen(first,second):
    v,a = first
    w,b = second
    nominal,_,_,lo,hi = certify(first,second)
    u,t = diff(v[0],w[0]),diff(a[0],b[0])
    sv,sw,sa,sb = map(objective,(v,w,a,b))
    radius = sum(math.isqrt(left*right) for left in (sv,sw) for right in (sa,sb))
    def support(s):
        return (objective(v,[s*r for r in t])+objective(w,[-s*r for r in t])+
                objective(a,[s*r for r in u])+objective(b,[-s*r for r in u]))
    lower = max(lo,nominal-4*(support(-1)+radius))
    upper = min(hi,nominal+4*(support(1)+radius))
    check(lower<=nominal<=upper)
    return lower,upper

def decision(lo,hi):
    if lo>0:
        return 1
    if hi<0:
        return -1
    if lo==hi==0:
        return 0
    return None


def small_domains():
    audits = []
    for n,q in ((4,2),(5,3),(6,3),(6,4),(6,6)):
        seen = {}
        maxima = {}
        axis = [(-1)**i*(i+1) for i in range(n)]
        for i in range(core["N"][n]):
            z = core["decode"](i,n)
            key = tuple(bucket(v,n,q) for v in z)
            middle,lower,upper = envelope(key,q)
            if key not in seen:
                seen[key] = ([*z],[*z])
            small,large = seen[key]
            residual = diff(z,middle)
            dot = sum(x*y for x,y in zip(residual,axis))
            norm = sum(x*x for x in residual)
            maxima[key] = [max(a,b) for a,b in zip(maxima.get(key,(0,0,0)),(dot,-dot,norm))]
            for j,r in enumerate(z):
                small[j] = min(small[j],r)
                large[j] = max(large[j],r)
                check(lower[j]<=r<=upper[j])
        check(len(seen)==patterns(n,q))
        for key,(small,large) in seen.items():
            middle,lo,hi = envelope(key,q)
            check(lo==small and hi==large)
            e = middle,lo,hi
            check([objective(e,axis,q),objective(e,[-x for x in axis],q),
                   objective(e,levels=q)]==maxima[key])
        audits.append(dict(t=n,bins=q,orders=core["N"][n],packets=len(seen)))
    return audits


def test(h):
    counts = {k:patterns(24,k) for k in (6,7,47)}
    check(counts[6]**2<2**128<counts[7]**2)
    check(counts[47]==core["N"][24])
    x = list(range(24))
    y = [1,0,*range(2,24)]
    v,w = ordinal(x),ordinal(y)
    check(pack(x,x)==pack(y,y)==pack(x,y)==pack(y,x))
    check(gap(v,w,v,w)==32 and gap(w,v,v,w)==-32)
    ambiguous = certify(unpack(pack(x,x)),unpack(pack(y,y)))
    check(decision(*ambiguous[3:]) is None)
    rejects = 0
    for a,b in ((0,OFFSET),(OFFSET,0),(0,LIMIT),(OFFSET,OFFSET),(2**63,1)):
        try:
            unpack(struct.pack("<QQ",a,b))
        except ValueError:
            rejects += 1
    check(rejects==5)
    rng = random.Random(810223)
    trials = {}
    for mode in ("exact18","paired24","reversed_pairs24","unrelated24","near_tie24"):
        n = 18 if mode=="exact18" else 24
        baseline = proved = mistakes = ties = coarse = 0
        for q in range(256):
            def values():
                return [rng.randrange(64) for _ in range(n)]
            x,y,a,b = (values() for _ in range(4))
            if mode in ("paired24","reversed_pairs24"):
                a = [v+rng.randint(-5,5) for v in x]
                b = [v+rng.randint(-5,5) for v in y]
                if mode=="reversed_pairs24":
                    a,b = b,a
            if mode=="near_tie24":
                y = x.copy()
                i,j = rng.sample(range(n),2)
                y[i],y[j] = y[j],y[i]
            vm = h if q<8 else None
            one,two = pack(x,a,vm),pack(y,b,vm)
            first,second = unpack(one,vm),unpack(two,vm)
            for raw,z in zip((x,a,y,b),(*first,*second),strict=True):
                check(all(l<=r<=h for l,r,h in zip(z[1],ordinal(raw),z[2],strict=True)))
            true = gap(*map(ordinal,(x,y,a,b)))
            nominal,low,high,lo,hi = certify(first,second)
            check(low<=lo<=true<=hi<=high)
            if mode=="exact18":
                check(nominal==true==lo==hi)
            coarse += int(decision(lo,hi) is not None)
            low2,high2 = sharpen(first,second)
            check(lo<=low2<=true<=high2<=hi)
            pred = decision(low2,high2)
            if pred is not None:
                check(pred==decision(true,true))
                proved += 1
            baseline += int(decision(low,high) is not None)
            mistakes += int(decision(nominal,nominal)!=decision(true,true))
            ties += int(true==0)
        trials[mode] = dict(pairs=256,box_certified=baseline,zero_sum_certified=coarse,certified=proved,abstain=256-proved,
                            unguarded_errors=mistakes,true_ties=ties,certified_errors=0)
    return dict(small=small_domains(),modes=trials,seed=810223,states={k:str(v) for k,v in counts.items()},
                offset=str(OFFSET),limit=str(LIMIT),bytes=16,invalid_rejected=rejects,
                ambiguous_swap=[32,-32],ambiguous_bounds=ambiguous[3:],real_samples=0,
                hia=dict(compiler=h.compiler,program_sha256=sha(core["ASM"].encode()),
                         steps=h.steps+h.vm.steps,calls=h.calls,public=h.public))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hia-deps",type=pathlib.Path,required=True)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    summary = test(core["Engine"](args.hia_deps))
    out = pathlib.Path(__file__).with_suffix(".json")
    result = json.dumps(summary,sort_keys=True,separators=(",",":")).encode()+b"\n"
    if args.check:
        check(out.read_bytes()==result)
    else:
        with out.open("xb") as f:
            f.write(result)
    print(result.decode())
