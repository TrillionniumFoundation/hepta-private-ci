"""Three-source, fixed-outside-option allocation. Offline. No payment or network API."""
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha1
from itertools import permutations
import json
from math import ceil
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
BITS = (1,2,4)
ZERO = (Q(0),)*3


def check(x):
    if not x:
        raise ValueError("inconsistent allocation or receipt")


def amount(x,s):
    return sum(a for b,a in zip(BITS,x) if b&s)


def floors(v):
    check(len(v)==8 and v[0]==0 and all(type(n) is int for n in v))
    cap = [max(0,t) for t in v]
    return [[min(cap[t] for t in range(8) if (s&~t).bit_count()<=j)
             for s in range(8)] for j in range(4)]


def price(b,whole=False):
    # b is indexed by bit mask. The entry for the full triple is never charged.
    single = tuple(b[i] for i in BITS)
    rem = [max(0,b[7^bit]-sum(single)+u) for bit,u in zip(BITS,single)]
    s = max(max(rem),Q(sum(rem),2))
    if whole:
        s = ceil(s)
    upper = [s-h for h in rem]
    check(min(upper)>=0 and sum(upper)>=s)
    if s==0:
        y = [0,0,0]
    else:
        y = [Q(s*u,sum(upper)) for u in upper]
        if whole:
            ranks = sorted(range(3),key=lambda i:(-(y[i]-int(y[i])),i))
            y = [int(a) for a in y]
            for i in ranks[:s-sum(y)]:
                y[i] += 1
    x = tuple(a+t for a,t in zip(single,y))
    check(all(amount(x,m)>=b[m] for m in range(1,7)))
    return sum(x),x


def cover(b,budget,whole=False):
    need,_ = price(b,whole)
    if need<=budget:
        alpha = Q(1)
    elif not whole:
        alpha = Q(budget,need)
    else:
        ratios = sorted({Q(j,d) for d in b[1:7] if d>0 for j in range(min(d,budget)+1)})
        lo,hi = 0,len(ratios)
        while hi-lo>1:
            mid = (lo+hi)//2
            if price([ceil(ratios[mid]*d) for d in b],True)[0]<=budget:
                lo = mid
            else:
                hi = mid
        alpha = ratios[lo]
    target = [ceil(alpha*v) if whole else alpha*v for v in b]
    spent,x = price(target,whole)
    spare = budget-spent
    check(spare>=0)
    if whole:
        x = tuple(a+spare//3+int(i<spare%3) for i,a in enumerate(x))
    else:
        x = tuple(a+Q(spare,3) for a in x)
    check(min(x)>=0 and sum(x)==budget)
    check(all(amount(x,c)>=alpha*b[c] for c in range(1,7)))
    return alpha,x,max(0,need-budget)


def marginal(v):
    out = [Q(0)]*3
    for order in permutations(range(3)):
        s = 0
        for i in order:
            old,s = s,s|(1<<i)
            out[i] += Q(v[s]-v[old],6)
    check(sum(out)==v[7])
    return tuple(out)


def advance(state,bit,add,target,limits):
    # The state contains all irreversible historical allocations, including departed owners.
    s,left,paid = state
    check(type(bit) is int and bit in BITS and type(add) is bool)
    if bool(s&bit)==add:
        return state
    if not add:
        check(left>0)
        left -= 1
    s ^= bit
    room = limits[left][s]-sum(paid)
    check(room>=0)
    # Deterministic tie-break in the smallest indivisible unit. No settlement interface.
    updated = list(paid)
    for i,unit in enumerate(BITS):
        if s&unit:
            step = min(room,target[i]-paid[i])
            updated[i] += step
            room -= step
    check(sum(updated)<=limits[left][s])
    check(all(0<=a<=b<=t for a,b,t in zip(paid,updated,target)))
    return s,left,tuple(updated)


def walk(x,j,limits):
    states = set()
    transitions = 0
    visits = 0
    @lru_cache(None)
    def visit(s,left,paid):
        nonlocal transitions,visits
        st = (s,left,paid)
        states.add(st)
        if s==7:
            check(paid==x)
            visits += 1
        old = sum(paid)
        count = 0
        for bit in BITS:
            add = not s&bit
            if not add and not left:
                continue
            after = advance(st,bit,add,x,limits)
            check(advance(after,bit,add,x,limits)==after)
            active,lft,out = after
            check(sum(out)==min(limits[lft][active],old+amount(x,active)-amount(paid,active)))
            transitions += 1
            count += visit(*after)
        if count==0:
            check(left==0 and s==7)
            return 1
        return count
    paths = visit(0,j,ZERO)
    return [len(states),transitions,visits,paths]


def assess(v):
    limits = floors(v)
    b = [max(0,n) for n in v]
    phi = marginal(v)
    out = []
    for j in range(4):
        budget = limits[j][7]
        a,x,t = cover(b,budget)
        y,z,w = cover(b,budget,True)
        check(y<=a)
        out.append(dict(budget=budget,share=list(map(str,x)),fraction=str(a),shortfall=str(t),
                        whole=list(z),whole_fraction=str(y),whole_shortfall=w,
                        rational_graph=walk(x,j,limits),integer_graph=walk(z,j,limits)))
    return dict(v=v,shapley=list(map(str,phi)),shapley_worst_deficit=str(max(
                [Q(0)]+[b[c]-amount(phi,c) for c in range(1,7)])),levels=out)


def panels(chain):
    prior = json.loads((ROOT/"review198.json").read_bytes())["result"]
    pins = json.loads((ROOT/"source198.json").read_bytes())
    def original(k):
        repo,revision,name,blob = pins[k]
        check(repo==1 and Path(name).name==k and len(revision)==40)
        raw = (chain/k).read_bytes()
        check(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==blob)
        return json.loads(raw)
    upstream = original("arrival_vt.json")["outcomes"]
    report = original("arrival_accounts.json")
    rows = {}
    for split in ("v","t"):
        for method in ("direct","guarded"):
            key = split+"/"+method
            x = upstream[split][method]
            y = [sum(x[str(i)]["language"][4:]) for i in range(8)]
            v = [t-y[0] for t in y]
            check(v==report[split][method]["new"]["gain"])
            check(floors(v)==report[split][method]["new"]["guaranteed"])
            rows[key] = v
    for key,r in json.loads((ROOT/"menu_retract_arm.json").read_bytes())["runs"].items():
        # Canonical 1=S,2=Q,4=M. The old local tables use 1=M,2=S,4=Q.
        old = r["by_state"]
        scores = [old[str((i&3)*2+(i>>2))] for i in range(8)]
        rows[key] = [v-scores[0] for v in scores]
    check(len(rows)==8)
    for key,v in rows.items():
        levels = floors(v)
        source = prior["credit"] if key in prior["credit"] else prior["local"]
        a,_,c,d = source[key]
        check((v[7],levels[1][7],levels[2][7])==(a,c,d))
    return rows


def results(chain):
    return dict(rows={k:assess(v) for k,v in panels(chain).items()},
                bit_order=["S","Q","M"],production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(results(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
