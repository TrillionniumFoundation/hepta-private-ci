"""Exact rational replay and sharp decision sets for a specified scalar telemetry relaxation."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


def require(x):
    if not x:
        raise ValueError("price audit failed")


def encode(delta,n):
    level = (abs(delta)+8*n)//(16*n)
    return level if delta>=0 else -level


def inverse(level,n,changed):
    # Integer endpoints under nearest rounding, with halves rounded away from zero.
    limit = changed*10000
    lo = max(-limit,(2*level-1)*8*n+int(level<=0))
    hi = min(limit,(2*level+1)*8*n-int(level>=0))
    require(lo<=hi and encode(lo,n)==encode(hi,n)==level)
    require(lo==-limit or encode(lo-1,n)<level)
    require(hi==limit or encode(hi+1,n)>level)
    return lo,hi


def state(x):
    a,b,c,f,d,_ = x
    q = int(a>0)
    u = int(q and b>0)
    right = a+q*b+u*c+f
    left = a+(2-q)*b+(1-u)*c+f
    t = int(right*(5-q-u)+left*(2+q+u)>0)
    v = t if (t-u)*d>0 else u
    return q,u,t,v


def options(bounds,ns):
    # Subdivide a and b at the strict sign predicate, d at each of <, =, >.
    # On each part the second offer is a threshold of a monotone linear form.
    def pieces(i):
        lo,hi = bounds[i]
        cuts = {lo,hi}
        if i in (0,1,4):
            cuts.update(j for j in (-1,0,1) if lo<=j<=hi)
        return sorted(cuts)
    choices = [pieces(i) for i in (0,1,4)]
    states = set()
    for a,b,d in product(*choices):
        for k in (0,1):
            vector = [a,b,bounds[2][k],bounds[3][k],d,0]
            states.add(state([F(v,n) for v,n in zip(vector,ns,strict=True)]))
    return states


def tests():
    for n in range(1,5):
        for level in range(-625,626):
            lo,hi = inverse(level,n,n)
            require(all(encode(x,n)==level for x in range(lo,hi+1)))
    tiny = [(-1,1),(-2,0),(0,2)]
    count = 0
    for v in product(tiny,repeat=5):
        ns = (3,1,2,1,2,1)
        bounds = list(v)+[(0,0)]
        brute = {state([F(x,n) for x,n in zip(raw,ns,strict=True)])
                 for raw in product(*(range(lo,hi+1) for lo,hi in bounds))}
        require(options(bounds,ns)==brute)
        count += 1
    return count


def replay():
    trace = Path(__file__).with_name("sharp_host_trace.json").read_bytes()
    require(sha256(trace).hexdigest()=="f53e3365be4d988076a13b5c4f0e8f14d20a53dd209f9da39f465678e1eeb7fe")
    rows = json.loads(trace)["records"]
    summary = Counter()
    ambiguity = []
    different = []
    for i,row in enumerate(rows):
        paid,host = row["prices"],row["host"]
        ns = [r["n"] for r in paid]
        net = [r["totals"][1]-r["totals"][0] for r in paid]
        exact = [F(x,16*n) for x,n in zip(net,ns,strict=True)]
        level = [r["gain"] for r in paid]
        require([encode(x,n) for x,n in zip(net,ns,strict=True)]==level)
        gaps = [r["n"]-r["counts"].get("equal",0) for r in paid]
        box = [inverse(g,n,k) for g,n,k in zip(level,ns,gaps,strict=True)]
        require(all(lo<=x<=hi for x,(lo,hi) in zip(net,box,strict=True)))
        actual = state(level)
        x,y = host["recovered"]
        require(actual==(host["rounds"][0][0],x,host["rounds"][1][0],y))
        require(host["adopted"]==[x,int(x!=y)])
        original = state(exact)
        possible = options(box,ns)
        require(original in possible)
        certain = len(possible)==1
        same_use = len({(s[1],s[3]) for s in possible})==1
        summary["path_certified"] += certain
        summary["uses_certified"] += same_use
        summary["different_paid_paths"] += actual!=original
        summary["different_uses"] += actual[1::2]!=original[1::2]
        if not certain:
            ambiguity.append([i,len(possible),int(same_use)])
        if original!=actual:
            different.append([i,actual,original])
    # Counterexamples. Restoring strict signs alone does not restore comparisons of sums.
    sample = [[1,16,0,0,0,0],[16,16,-74,0,-16,0]]
    results = []
    for nets in sample:
        levels = [encode(z,1) for z in nets]
        results.append(dict(raw=nets,encoded=levels,original=state(nets),actual=state(levels)))
    require(results[0]["original"][1]!=results[0]["actual"][1])
    require(results[1]["original"][3]!=results[1]["actual"][3])
    return dict(trace=sha256(trace).hexdigest(),cases=len(rows),tests=tests(),summary=summary,
                ambiguity=ambiguity,different=different,examples=results)


if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
