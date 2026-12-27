"""Independent integer cone clipping and direct witness check. All routing is retrospective."""
from hashlib import sha256
from itertools import combinations,product
import json
from math import gcd

from group_complete_review import expanded
from group_credit_review import MENU
from price_memory_review import FIXED,check,load,total
from week_share_review import ARMS,cases

AXES = tuple(tuple(int(i==j) for i in range(4)) for j in range(4))


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def ok(v,strict,weak):
    return all(dot(v,t)>0 for t in strict) and all(dot(v,t)>=0 for t in weak)


def clip(rays,plane,bit):
    pos,neg,zero = [],[],[]
    for v,face in rays:
        t = dot(v,plane)
        if t<0:
            neg.append((v,face,-t))
        elif t>0:
            pos.append((v,face,t))
        else:
            zero.append((v,face|bit))
    if not pos:
        return zero
    result = [(v,f) for v,f,t in pos]+zero
    for x,a,s in pos:
        for y,b,t in neg:
            common = a&b
            if common.bit_count()<2 or any(z!=x and z!=y and common&c==common for z,c in rays):
                continue
            v = tuple(t*i+s*j for i,j in zip(x,y,strict=True))
            g = gcd(*v)
            result.append((tuple(i//g for i in v),common|bit))
    return result


def extend(state,option):
    rays,nextbit,must = state
    for strict,rows in [(True,option[1]),(False,option[2])]:
        for plane in rows:
            if min(plane)>=int(strict):
                continue
            rays = clip(rays,plane,nextbit)
            if not rays:
                return None
            if strict:
                must |= nextbit
            nextbit <<= 1
            active = must
            for _,f in rays:
                active &= f
            if active:
                return None
    return rays,nextbit,must


def witness(options):
    def combine(state,i):
        if i==len(options):
            v = tuple(map(sum,zip(*(x for x,_ in state[0]),strict=True)))
            check(min(v)>=0 and max(v)>0 and all(any(ok(v,x[1],x[2]) for x in group) for group in options))
            return v
        for option in options[i]:
            new = extend(state,option)
            if new:
                found = combine(new,i+1)
                if found:
                    return found
        return None
    return combine(([(v,15^(1<<i)) for i,v in enumerate(AXES)],16,0),0)

LABELS = ("retention","coverage")
RULES = {
    "retention":[(1,7,2,54),(5,0,44,15),(22,23,0,19)],
    "coverage":[(42,1,0,21),(6,28,25,5),(5,0,7,52)],
    "shared":[(0,2,0,62),(7,0,57,0),(53,1,0,26),(17,12,6,29)],
}
CLIQUES = {
    "retention":[[8,18,23]],
    "coverage":[[30,33,43],[34,40,50]],
    "shared":[[8,18,23,50],[8,18,23,58]],
}


def vector(group,k):
    a,b = group["early"][k]
    return 18*a,18*b,18*group["tail"][k],group["peers"][k]


def option(g,k):
    strict,weak = [],[]
    rank = lambda v:(v!=g["best"],MENU.index(v))
    for j in MENU:
        if j!=k:
            gap = tuple(a-b for a,b in zip(vector(g,j),vector(g,k),strict=True))
            (strict if rank(j)<rank(k) else weak).append(gap)
    return None,strict,weak


def reprove():
    expected = load("group_common.json")
    cross = load("group_union.json")["cross"]
    pool = {}
    for offset,label in enumerate(LABELS):
        groups,_ = expanded(label)
        rows,_ = cases(label)
        bits = []
        keys = []
        for i,(g,r) in enumerate(zip(groups,rows,strict=True)):
            winners = []
            for key in [g["best"]]+[v for v in MENU if v!=g["best"]]:
                proposal = option(g,key)
                supported = witness([[proposal]]) is not None
                bits.append(int(supported))
                if supported and r[key][0]<r[g["best"]][0]:
                    winners.append(proposal)
            if winners:
                keys.append(i)
                pool[i+30*offset] = winners
        check(sha256(bytes(bits)).hexdigest()==load("group_support.json")[label]["reach"]["trace"])
        check(keys==expected[label]["possible"])
    observed = []
    for i,j in combinations(pool,2):
        if witness([pool[i],pool[j]]) is None:
            observed.append((i,j))
    previous = [tuple(v) for v in expected["retention"]["edges"]]+[tuple(v) for v in cross]
    previous.extend((i+30,j+30) for i,j in expected["coverage"]["edges"])
    check(observed==sorted(previous))
    for name,cliques in CLIQUES.items():
        for c in cliques:
            check(len(c)==len(RULES[name]) and all(t in observed for t in combinations(c,2)))
        left = [i for i in pool if i<30]
        right = [i for i in pool if i>=30]
        for a,b in product(combinations(left,24),combinations(right,24)):
            keep = set(a if name=="retention" else b if name=="coverage" else a+b)
            check(any(set(c)<=keep for c in cliques))
    return dict(pairs=len(pool)*(len(pool)-1)//2,conflicts=len(observed),cliques=CLIQUES)


def direct(label,menu):
    groups,_ = expanded(label)
    rows,_ = cases(label)
    best = min((*FIXED,*ARMS),key=lambda a:(total(rows,a,0),-total(rows,a,1),a))
    routing = []
    for g,r in zip(groups,rows,strict=True):
        def choose(w):
            return min(MENU,key=lambda k:(sum(u*v for u,v in zip(w,vector(g,k),strict=True)),
                                          k!=g["best"],MENU.index(k)))
        candidates = [choose(w) for w in menu]
        route = min(range(len(menu)),key=lambda j:(r[candidates[j]][0],-r[candidates[j]][1]))
        routing.append(route)
        r["oracle"] = r[candidates[route]]
        for a,b in (("E","best"),("F","F"),("V","V")):
            r[a] = r[g[b]]
    wins = sum(r["oracle"][0]<r["E"][0] for r in rows)
    margins = [sum(r["E"][0]-r["oracle"][0] for r in rows[i:i+10]) for i in (0,10,20)]
    loss = total(rows,"oracle",0)
    hits = total(rows,"oracle",1)
    refs = ("E","G","F","V",best)
    gains = {k:[total(rows,k,0)-loss,hits-total(rows,k,1)] for k in refs}
    passed = wins>=24 and min(margins)>0 and all(a>0 and b>=0 for a,b in gains.values())
    return dict(wins=wins,margins=margins,loss=loss,hits=hits,gains=gains,routing=routing,passed=passed)


if __name__=="__main__":
    proofs = reprove()
    outcomes = {label:{key:direct(label,RULES[key]) for key in (label,"shared")} for label in LABELS}
    print(json.dumps(dict(proofs=proofs,outcomes=outcomes,rules=RULES),sort_keys=True,indent=2))
