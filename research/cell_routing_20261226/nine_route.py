"""Finite development menu. A route is sampled exactly once before a trajectory."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
import gzip
from itertools import combinations
import json
from pathlib import Path
import sys

from nine_marginal import K,LAWS,SPLITS,check,bounds,describe,floor,pin,present,subtract,verify
from nine_side import MENU

DEVELOPMENT = "e48dfaadbc248bb752f5dde983a6a4c80c021015790793d9a736c778f8ad097f"
KEYS = [(s,l) for s in (*SPLITS,"pooled") for l in LAWS]
SCALES = (1000,1000,40)
DEN = 16


def collect(path):
    check(pin(path.read_bytes())["sha256"]==DEVELOPMENT,"dev run")
    bank = defaultdict(list)
    with gzip.open(path,"rt") as f:
        for i,line in enumerate(f):
            r = json.loads(line)
            s = SPLITS[i%2]
            check(r["index"]==i//2 and r["split"]==s and set(r["laws"])==set(LAWS),"pair")
            for law,arms in r["laws"].items():
                check(set(arms)==set(MENU),"menu")
                for arm,dist in arms.items():
                    bank[s,law,arm].append(verify(dist))
    check(len(bank)==4*len(MENU) and all(len(x)==512 for x in bank.values()),"size")
    for law in LAWS:
        for a in MENU:
            bank["pooled",law,a] = bank["iid",law,a]+bank["ood",law,a]
    return bank


class Surface:
    def __init__(self,arms):
        n, = {len(rows) for rows in arms.values()}
        self.mass = n*K
        self.axis = sorted({-u for rows in arms.values() for _,_,t in rows for u,_ in t},
                           reverse=True)
        self.scale = max(x.denominator for x in self.axis)
        check(all(self.scale%x.denominator==0 for x in self.axis),"dyadic support")
        self.loss = [x.numerator*(self.scale//x.denominator) for x in self.axis]
        self.table = {}
        for label,rows in arms.items():
            atoms = Counter()
            for _,_,r in rows:
                for u,p in r:
                    atoms[-u] += floor(p*K)
            left = self.mass-sum(atoms.values())
            check(0<=left<=sum(len(t) for _,_,t in rows),"probability rounding")
            cdf,area = [0],[0]
            for v,x in zip(self.axis,self.loss,strict=True):
                cdf.append(cdf[-1]+atoms[v])
                area.append(area[-1]+atoms[v]*x)
            self.table[label] = (left,cdf,area,bounds([v[0] for v in rows]),
                                 bounds([v[1] for v in rows]))
        self.baseline = self.point("e6","e6",0)

    def point(self,a,b,k):
        d = DEN-k
        check(0<=k<=DEN,"weight")
        p,c,u,ma,na = self.table[a]
        q,h,v,mb,nb = self.table[b]
        total = DEN*self.mass
        slack = d*p+k*q

        def endpoint(worst):
            # Add residual at the largest or smallest loss in this panel.
            # The residual and threshold may lie in the same boundary atom.
            add = slack if worst else 0
            low,high = 0,len(self.loss)
            while low<high:
                mid = (low+high)//2
                if 20*(d*c[mid+1]+k*h[mid+1]+add)>=total:
                    high = mid
                else:
                    low = mid+1
            idx = min(low,len(self.loss)-1)
            before = 20*(d*c[idx]+k*h[idx]+add)
            area = 20*(d*u[idx]+k*v[idx]+add*self.loss[0])
            return Q(area+(total-before)*self.loss[idx],total*self.scale)

        def blend(x,y):
            return tuple((d*m+k*n)/DEN for m,n in zip(x,y,strict=True))
        return blend(ma,mb),(endpoint(False),endpoint(True)),blend(na,nb)

    def gain(self,a,b,k):
        m,r,n = self.point(a,b,k)
        m0,r0,n0 = self.baseline
        x,y,z = subtract(m,m0),subtract(r0,r),subtract(n0,n)
        return x,y,z,tuple(x[j]+y[j]/4+z[j]/100 for j in (0,1))


def direct(first,second,k):
    rows = []
    for (ma,na,pa),(mb,nb,pb) in zip(first,second,strict=True):
        table = Counter()
        for atoms,w in ((pa,DEN-k),(pb,k)):
            if w:
                for u,p in atoms:
                    table[u] += p*w/DEN
        rows.append((((DEN-k)*ma+k*mb)/DEN,((DEN-k)*na+k*nb)/DEN,tuple(table.items())))
    return describe(rows)


def crosscheck(values,truth):
    for (a,b),(c,d) in zip(values,truth,strict=True):
        check(max(a,c)<=min(b,d) and max(b,d)-min(a,c)<Q(1,10**20),"direct joint check")


def criterion(gains):
    return (min(row[j][0]*v for row in gains for j,v in enumerate(SCALES)),
            min(row[3][0] for row in gains))


def rank(surfaces):
    winners = []
    viable = 0
    count = 0
    for a,b in [*((a,a) for a in MENU),*combinations(MENU,2)]:
        choices = []
        for k in ((0,) if a==b else range(1,DEN)):
            g = [v.gain(a,b,k) for v in surfaces.values()]
            score,jmin = criterion(g)
            viable += int(score>0)
            count += 1
            key = (-score,-jmin,int(a!=b),a,b,f"{k:02}")
            choices.append((key,k,g))
        key,k,g = min(choices)
        out = dict(first=a,second=b,n=k,score_floor=floor(-key[0]*10**15),
                   J_floor=floor(-key[1]*10**18),
                   eligible=sum(int(-x[0][0]>0) for x in choices))
        winners.append((key,out,g))
    winners.sort()
    return winners,count,viable


def run(path):
    bank = collect(path)
    surfaces = {key:Surface({name:bank[(*key,name)] for name in MENU}) for key in KEYS}
    for key,v in surfaces.items():
        for name in MENU:
            crosscheck(v.point(name,name,0),describe(bank[(*key,name)]))
    winners,n,count = rank(surfaces)
    check(n==1816 and len(winners)==136,"finite menu")
    _,choice,gains = winners[0]
    a,b,k = (choice[y] for y in ("first","second","n"))
    for key,v in surfaces.items():
        crosscheck(v.point(a,b,k),direct(bank[(*key,a)],bank[(*key,b)],k))
    print(choice,n,count,flush=True)
    return dict(schema="hepta.nine.routing.development.v1",raw=DEVELOPMENT,
                new_worlds=0,qualification=False,active=False,routes=n,viable=count,
                panels=KEYS,denominator=DEN,score_scale=10**15,display_scale=10**18,
                ranking=[entry for _,entry,_ in winners],
                leading_gains=[list(map(present,v)) for v in gains],
                eligible_singles=[entry["first"] for _,entry,_ in winners
                                  if entry["first"]==entry["second"] and entry["eligible"]])


if __name__=="__main__":
    result = run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("x") as f:
        f.write(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
