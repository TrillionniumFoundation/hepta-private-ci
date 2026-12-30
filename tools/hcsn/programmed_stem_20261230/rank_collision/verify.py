"""Independent inverse proof. Reads only count tables. Does not import the primal solver."""
from bisect import bisect_left
from fractions import Fraction
from hashlib import sha256
from itertools import combinations,product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = 'bde4c8c5725fc978115bc39f143f8aaf5c1781966405fa6c28ea89d609d1e5e1'


def require(ok):
    if not ok:
        raise AssertionError('independent check failed')


def checksum(values):
    return sha256(json.dumps(values,separators=(',',':')).encode()).hexdigest()


def inverse(items,robust):
    # Exact gain -> least spend. Split bounded multiplicities into binary bundles.
    max_gain = sum(g*t for t,f,r,g in items)
    high = 1+sum(r*(t+f) for t,f,r,g in items)
    cost = [high]*(max_gain+1)
    cost[0] = 0
    present = 0
    for t,f,r,g in items:
        if not g:
            continue
        saved = cost.copy()
        amount = g
        size = 1
        while amount:
            q = min(amount,size)
            amount -= q
            size *= 2
            gain,spend = q*t,q*f
            present += gain
            for target in range(present,gain-1,-1):
                trial = cost[target-gain]+spend
                if trial<cost[target]:
                    cost[target] = trial
        if robust:
            charge = (r-g)*(t+f)
            cost = [min(a,b+charge) for a,b in zip(saved,cost)]
    for i in range(max_gain-1,-1,-1):
        if cost[i+1]<cost[i]:
            cost[i] = cost[i+1]
    exact = []
    v = 0
    for b in range(cost[-1]+1):
        while v<max_gain and cost[v+1]<=b:
            v += 1
        exact.append(v)
    require(all(bisect_left(exact,q)==b for q,b in enumerate(cost)))
    return cost,exact


def direct_class(items):
    points = set()
    for mask in range(1<<len(items)):
        b = gain = 0
        for i,(t,f,r,g) in enumerate(items):
            if mask&(1<<i):
                gain += t*g
                b += r*(t+f)-g*t
        points.add((b,gain))
    return [list(q) for q in sorted(points) if not any(
        x<=q[0] and y>=q[1] and (x,y)!=q for x,y in points)]


def verify_oracle(items,values,report):
    deltas = []
    for block in report['oracle_deltas']:
        seq = block['cycle']*block['repeat']
        for offset,new in block['changes']:
            seq[offset] = new
        deltas.extend(seq)
    require(deltas==[y-x for x,y in zip(values,values[1:])])
    # The support-function dual attains its minimum at zero or some t/f.
    lines = [(0,1,sum(t*g for t,f,r,g in items))]
    for u,w,_,_ in items:
        lines.append((u,w,sum(g*max(0,w*t-u*f) for t,f,r,g in items)))
    density = sorted(items,key=lambda q:-Fraction(q[0],q[1]))
    greedy_fails = floor_fails = gap = 0
    for b,best in enumerate(values):
        u,w,a = lines[0]
        y = u*b+a
        for t,f,c in lines[1:]:
            z = t*b+c
            if z*w<y*f:
                y,w = z,f
        require(y>=best*w)
        floor_fails += int(y//w>best)
        gap = max(gap,Fraction(y-best*w,w))
        remaining = b
        greedy = 0
        for t,f,r,g in density:
            count = min(remaining//f,g)
            remaining -= count*f
            greedy += count*t
        greedy_fails += int(greedy<best)
    trial = report['counterexamples']
    require(floor_fails==trial['floor_LP_too_large'])
    require(greedy_fails==trial['density_greedy_misses'])
    require(gap==Fraction(*trial['largest_LP_gap']))


def panel(data,report):
    items = []
    for t,f,r,c,m,h in data['classes']:
        g,rem = divmod(m,f)
        require(not rem and g*t==c and h==r*(t+f)-c)
        items.append((t,f,r,g))
    need,exact = inverse(items,False)
    worst,robust = inverse(items,True)
    require(checksum(exact)==report['oracle_curve_sha256'])
    require(checksum(robust)==report['robust_curve_sha256'])
    digit = direct_class(items)
    require(digit==report['digit_breakpoints'])
    verify_oracle(items,exact,report)
    for percent,target,x,y,z in report['inverse']:
        require(target==(len(need)-1)*percent//100+int((len(need)-1)*percent%100!=0))
        require([x,y,z]==[need[target],worst[target],min(h for h,v in digit if v>=target)])
    for sample in report['examples']:
        b = sample['budget']
        for key,front in (('oracle',exact),('worst_permutation',robust)):
            w = sample[key]
            total = spent = 0
            for count,(t,f,r,g) in zip(w['x'],items,strict=True):
                require(0<=count<=g)
                total += count*t
                spent += count*f
                if count and key=='worst_permutation':
                    spent += (r-g)*(t+f)
            require(total==front[min(b,len(front)-1)]==w['gain'])
            require(bisect_left(front,total)==spent==w['spent']<=b)
    return dict(integer_budgets=len(exact),worst_permutation_budgets=len(robust),
                targets_per_curve=len(need),class_subsets=1024)


def permutations():
    checked = 0
    for r in range(7):
        for g in range(r+1):
            labels = [set(q) for q in combinations(range(r),g)]
            for k in range(r+1):
                for chosen in combinations(range(r),k):
                    realized = [len(truth.intersection(chosen)) for truth in labels]
                    require(min(realized)==max(0,g+k-r) and max(realized)==min(k,g))
                    checked += len(labels)
    return checked


def tiny():
    # Explicitly vary which pairs are good, then try every fixed subset of pair IDs.
    items = [(4,3,3,2),(3,2,3,2),(2,4,2,1)]
    drawings = list(product(*[list(combinations(range(r),g)) for t,f,r,g in items]))
    policies = list(product(*[range(1<<r) for t,f,r,g in items]))
    hmax = sum(r*(t+f) for t,f,r,g in items)
    a,b = [0]*(hmax+1),[0]*(hmax+1)
    for masks in policies:
        worst_gain = hmax
        worst_harm = 0
        for labels in drawings:
            tp = fp = 0
            for (t,f,r,g),correct,mask in zip(items,labels,masks):
                for i in range(r):
                    if mask&(1<<i):
                        for voice in range(t+f):
                            if i in correct and voice<t:
                                tp += 1
                            else:
                                fp += 1
            worst_gain = min(worst_gain,tp)
            worst_harm = max(worst_harm,fp)
            a[fp] = max(a[fp],tp)
        b[worst_harm] = max(b[worst_harm],worst_gain)
    for robust,curve in enumerate((a,b)):
        for h in range(1,hmax+1):
            curve[h] = max(curve[h],curve[h-1])
        _,answer = inverse(items,bool(robust))
        require(curve==answer+[answer[-1]]*(len(curve)-len(answer)))
    return dict(policies=len(policies),assignments=len(drawings),budgets=hmax+1)


def main():
    raw = (HERE/'SUMMARY.json').read_bytes()
    require(sha256(raw).hexdigest()==PIN)
    rows = json.loads(raw)['panels']
    reported = json.loads((HERE/'RESULTS.json').read_bytes())['panels']
    results = {name:panel(rows[name],reported[name]) for name in sorted(rows)}
    print(json.dumps(dict(verified=results,label_subset_pairs=permutations(),tiny=tiny(),
                     training=False,raw_observations_loaded=False),sort_keys=True,indent=1))


if __name__=='__main__':
    main()
