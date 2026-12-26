"""Independent trial counting and complete search over future observation decisions."""
from collections import Counter
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
from random import Random
import sys

from option_law import draws
from option_policy import BAD,LEVELS,LIMIT,Machine,audit,estimate,train
from sense_prepare import HERE,check,digest


def direct(key):
    a,b,c,*extra = key
    m = int(a==b==1)
    samples = [(0,a),(1,a),(a,b),(0,b),(m,c)]
    samples.extend((t,x) for x in extra for t in (0,1))
    def mean(t):
        vals = [int(z==t) for i,z in samples if i==t]
        return Fraction(sum(vals),len(vals))
    return int(mean(1)>mean(0))


def alternatives(key,rows,free):
    # Signed returns without an offset. Keep all payoff and quantity pairs,
    # including ties and inferior continuation plans. Do not optimize subtrees.
    p = key[0]*key[1]
    nodes = []
    for q in ((0,1) if free else (direct(key),)):
        total = sum(w*g*(q if x[6]==q else p) for x,g,w in rows)
        nodes.append((total,0))
    if len(key)<6:
        left,right = [alternatives(key+(i,),[r for r in rows if r[0][len(key)]==i],free) for i in (0,1)]
        mass = sum(row[2] for row in rows)
        nodes.extend((s+t,w+v+mass) for s,w in left for t,v in right)
    return nodes


def inputs(m):
    n = 0
    for level in LEVELS:
        for key in level:
            check(m.proposals[key]==direct(key),"proposal")
            n += 1
    j = 0
    for a,b,c,k,s in product(range(3),range(3),range(3),range(5),range(6)):
        if max(a,b,c)>1 or k>3 or s>k:
            check(m.propose(a,b,c,k,s)==BAD,"invalid counts")
            j += 1
    for y in product((0,1,2,BAD),repeat=3):
        check(m.apply(*y)==(BAD if max(y)>1 else sorted(y)[1]),"verdict")
    full = json.loads((HERE/"withheld_full.json").read_bytes())
    live = 0
    for k in range(4):
        path = HERE/("withheld_grid"+(str(k) if k else "")+".json")
        check(digest(path)==full[str(k)]["sha256"],"host input")
        labels = product(range(2),repeat=5+k)
        for y,r in zip(labels,json.loads(path.read_bytes())["records"],strict=True):
            q = m.proposals[y[:-2]]
            check(q==r["rounds"][1][0] and m.apply(y[0]*y[1],q,y[-2])==r["recovered"][1],"live")
            live += 1
    tests = 0
    for w,p in product((0,1,2,13,LIMIT,LIMIT+1,BAD),(0,1,64,1088,2176,2177,BAD)):
        values = [0,1,BAD]
        if w<=LIMIT:
            values += [w*1088,w*2176,w*2176+1]
        for u,l,r in product(values,repeat=3):
            expected = BAD
            if w<=LIMIT and p<=2176 and max(u,l+r)<=w*2176:
                paid = l+r-p*w
                expected = max(u,paid)*2+int(paid>u)
            check(m.backup(u,l,r,w,p)==expected,"price or bounds")
            tests += 1
    return dict(histories=n,invalid_counts=j,verdicts=64,live=live,backups=tests)


def laws():
    for u,v in ((0,0),(0,16),(16,0),(8,8),(2,9),(7,12),(13,3)):
        yield list(draws("observed",u,v,0,960,1088))
    for i,j,h in ((0,8,4),(1,6,3),(3,8,7),(3,5,2),(2,7,4),(2,5,1)):
        yield list(draws("latent",i,j,h,960,1088))
    rng = Random(9146)
    for _ in range(11):
        yield [(tuple(rng.randrange(2) for i in range(7)),rng.randint(-1088,960),rng.randrange(10000))
               for j in range(rng.randrange(1,500))]


def run(m):
    counts = Counter()
    prices = (0,1,8,32,64,96,128,512,1088,2176)
    for rows in laws():
        counts["distributions"] += 1
        stats = estimate(m,rows)
        for flex in (False,True):
            reference = []
            for key in LEVELS[0]:
                nodes = alternatives(key,[r for r in rows if r[0][:3]==key],flex)
                check(len(nodes)==(1446 if flex else 26),"enumeration")
                counts["policies"] += len(nodes)
                reference.append(nodes)
            previous = None
            for p in prices:
                policy,values = train(m,stats,p,flex)
                actual = audit(m,policy,rows,p)
                truth = tuple(max(r-p*k for r,k in nodes) for nodes in reference)
                check(values==truth and sum(values)==actual["net"],"optimal net")
                exposure = sum(j*n for j,n in enumerate(actual["paid"]))
                check(previous is None or previous>=exposure,"price monotonicity")
                previous = exposure
                counts["individual_values"] += len(values)
                counts["complete_plans_scored"] += sum(map(len,reference))
    return dict(comparisons=counts,arguments=inputs(m),kernel=digest(HERE/"option_kernel.json"),
                code={f:digest(HERE/f) for f in ("option_policy.py","option_law.py","option_verify.py")})


if __name__=="__main__":
    m = Machine(Path(sys.argv[1]))
    try:
        print(json.dumps(run(m),sort_keys=True,indent=2))
    finally:
        m.close()
