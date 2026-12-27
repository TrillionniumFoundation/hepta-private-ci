"""Exact post-hoc marginal certificates. No optimization library or external samples."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXED = ("M8","cache","west","left","right","switch","tie_left","both","boost")
NAMES = FIXED+("guard","gepa","minimum","recent")
# Coordinates per comparator are savings, hit difference and strict wins.
R = range(5)
M = range(39)
LOWER = {4:930478,14:7297036,17:2980392,20:1062164,21:1028,23:1362560,29:239759}
UPPER = {4:116125,5:79868,14:828882,17:76552,20:30586,21:3138,23:23634}
SMALL = {4:1570,14:97545,17:39681,21:458,29:8401}


def check(ok):
    if not ok:
        raise ValueError("season marginal certificate")


def panel():
    costs = []
    raw = []
    stations = 0
    for i in R:
        data = (HERE/f"season_score_{i}.json").read_bytes()
        raw.append(sha256(data).hexdigest())
        q = json.loads(data)
        check(q["index"]==i and q["active"]=="guard")
        ids = dict(zip(FIXED,range(9),strict=True))
        ids.update(q["choice"]["choices"])
        frame = []
        stations += len(q["table"])
        for opt in range(9):
            row = []
            for cmp in NAMES:
                x = y = z = 0
                for t in q["table"].values():
                    h,c,p = t[opt]
                    j,d,r = t[ids[cmp]]
                    check(p==r)
                    x += d-c
                    y += h-j
                    z += int(c<d)
                row.extend([x,y,z])
            frame.append(row)
        costs.append(frame)
    check(stations==38)
    return costs,raw


def linear(rows):
    # Small exact system for the stated support and tight inequalities.
    a = [[F(t) for t in row] for row in rows]
    n = len(a)
    check(all(len(r)==n+1 for r in a))
    for j in range(n):
        k = next(i for i in range(j,n) if a[i][j])
        a[k],a[j] = a[j],a[k]
        pivot = a[j][j]
        a[j] = [v/pivot for v in a[j]]
        for i in range(n):
            if i!=j and a[i][j]:
                a[i] = [v-a[i][j]*w for v,w in zip(a[i],a[j],strict=True)]
    return [r[-1] for r in a]


def witness(p,domain,support,dual,min_boost=None):
    # For the min-boost problem min_boost denotes the required savings floor.
    minimize = min_boost is not None
    slots = [(i,k) for i,item in enumerate(support) for k in item]
    check(len(support)==5 and len(slots)==len(set(slots)) and all(k in domain for _,k in slots))
    check(all(j in M and type(a)==int and a>0 for j,a in dual.items()))
    def target(j):
        return (min_boost if minimize else 0,0,19)[j%3]
    def equation(j):
        return [p[i][k][j] for i,k in slots]+([] if minimize else [-int(j%3==0)])+[target(j)]
    rows = [[int(i==t) for i,_ in slots]+([] if minimize else [0])+[1] for t in R]
    sol = linear(rows+[equation(j) for j in dual])
    floor = F(min_boost) if minimize else sol.pop()
    check(min(sol)>=0 and floor>=0)
    w = dict(zip(slots,sol,strict=True))
    check(all(sum(u for (t,_),u in w.items() if t==i)==1 for i in R))
    y = [sum(u*p[i][k][j] for (i,k),u in w.items()) for j in M]
    check(all(y[j]>=(floor,0,19)[j%3] for j in M))
    check(all(y[j]==(floor,0,19)[j%3] for j in dual))
    # Nonnegative weighted sum <= sum of per-period maxima. The boost
    # penalty is charged only in March-April even if it is used elsewhere.
    coefficient = sum(a for j,a in dual.items() if j%3==0)
    penalty = 21527147 if minimize else 0
    def score(i,k):
        return sum(a*p[i][k][j] for j,a in dual.items())-penalty*int(i==1 and k==8)
    caps = [max(score(i,k) for k in domain) for i in R]
    check(all(score(i,k)==caps[i] for (i,k),u in w.items() if u))
    constant = 19*sum(a for j,a in dual.items() if j%3==2)-sum(caps)
    beta = w.get((1,8),F(0))
    check(coefficient>0 and coefficient*floor+constant==penalty*beta)
    return dict(floor=str(floor),beta=str(beta),weights=[{FIXED[k]:str(w[i,k]) for k in s} for i,s in enumerate(support)],
                menu=[FIXED[k] for k in domain],caps=caps,constant=constant,coefficient=coefficient,penalty=penalty,
                dual=dual,expected={k:list(map(str,y[3*i:3*i+3])) for i,k in enumerate(NAMES)})


def main():
    p,hashes = panel()
    all9 = tuple(range(9))
    inf = ((1,3),(0,8),(4,5,6,7),(1,2),(0,2))
    min0 = witness(p,all9,inf,LOWER,0)
    min1 = witness(p,all9,inf,LOWER,1)
    small = witness(p,(*range(6),8),((1,3),(8,),(4,5),(1,2,5),(2,)),SMALL)
    full = witness(p,all9,((1,3,6),(8,),(4,5,7),(1,5,7),(2,)),UPPER)
    check(min0["constant"]==10237087 and min0["coefficient"]==1028)
    check(min0["constant"]==min1["constant"] and min0["beta"]=="10237087/21527147")
    check(small["floor"]=="105640/229" and full["floor"]=="1011800/1569")
    count = joint = 0
    for path in product(all9,repeat=5):
        count += 1
        rows = [p[i][path[i]] for i in R]
        joint += int(all(sum(t[j] for t in rows)>=(1,0,19)[j%3] for j in M))
    check(count==59049 and joint==0)
    return dict(posthoc=True,files=hashes,paths=count,all_conditions=joint,new_samples=0,
                infimum=min0,savings_one=min1,plus_boost=small,full=full)


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
