"""Independent household parsing, feature construction, forest walk and receipt matching."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from pathlib import Path
from struct import iter_unpack
import sys

import numpy as np

from london_check import leaves
from weekly_verify import (HERE,base_bits,choose,construct,cost,fingerprint,prices,
                           read_json,require)

FIXED = ("old","mixed","wrong_day","slow","median","flat")
POLICIES = ("G","P","H","inherited")
METHODS = (*FIXED,*POLICIES)
LEVELS = [0,1,2,4,8]


def raw_table(folder,wave,phase,n):
    key = f"{wave}-{phase}"
    path = folder/key
    require(fingerprint(path)==read_json("retention_index.json")["pieces"][key],"part")
    rows = path.read_text(encoding="ascii").splitlines()
    require(len(rows)==370,"households")
    def convert(raw):
        q = Fraction(raw)
        require(q>=0,"negative load")
        return int(q*1000+Fraction(1,2))
    result = {j:[convert(x) for x in row.split(",")] for j,row in enumerate(rows,1)}
    require(all(len(v)==n for v in result.values()),"observations")
    return result


def columns(x,earlier,p):
    weeks = len(earlier)//28
    initial = construct(x,earlier[-28:] if weeks else None,p)
    variants = dict(old=initial,flat=construct(x,None,p))
    now = np.asarray(x,dtype=float)/p
    past = np.asarray(earlier if weeks else x,dtype=float).reshape(-1,28)/p
    last = past[-1]
    avg = past.mean(axis=0)
    middle = np.median(past,axis=0)
    spread = abs(past-middle).mean(axis=0)
    for key in ("median","wrong_day","slow","mixed"):
        v = initial.copy()
        traces = avg if key=="slow" else middle
        order = [(j-8)%28 if key=="wrong_day" else j for j in range(28)]
        gap = abs(now-traces[order]).reshape(7,4)
        for j,t in enumerate(order):
            a,b = divmod(j,4)
            z = now[j]
            d = gap[a,b]
            if key=="mixed":
                data = [last[j],abs(z-last[j]),middle[j],d,weeks,spread[j],z-last[j],
                        abs(z-avg[j])/(1+spread[j]),d/(1+middle[j])]
            else:
                r = traces[t]
                data = [r,d,gap.mean(),z-r,weeks,spread[t],gap[:,b].mean(),
                        gap[a].mean(),(1+z)/(1+r)]
            v[j,16:21] = data[:5]
            v[j,31:] = data[5:]
        variants[key] = v
    return variants


def deployed(entry,k):
    s = entry["search"]
    choices = s["choices"]["D"]
    require(choices[:2]==[s["P"],s["H"]],"H and P")
    result = dict(G=s["gepa"],P=s["P"],H=s["H"],inherited=choices[LEVELS.index(k)])
    require(all(x in s["accepted"] for x in result.values()),"eligibility")
    return result


def scores(design,root,g,entry):
    expected = {}
    for name in FIXED:
        data = np.vstack([item[name] for item in design])
        values = leaves(name,data,root,g,entry["files"][name])
        total = np.zeros(37*28,dtype=np.float64)
        for tree in values:
            total += tree
        expected[name] = [[round(float(t)*10**6) for t in row]
                          for row in (total/48).reshape(37,28)]
    return expected


def review(folder,root,work,wave,freeze):
    a = raw_table(folder,wave,"A",140)
    c = raw_table(folder,wave,"C",168)
    terms = prices(a)
    file = f"retention_fit{wave}.json"
    training = read_json(file)
    require(fingerprint(HERE/file)==freeze and training["wave"]==wave,"freeze")
    require(all(fingerprint(HERE/f)==d for f,d in training["frozen"].items()),"source")
    arms = ("parent",*METHODS)
    by_group = [defaultdict(Counter) for _ in range(10)]
    by_week = [defaultdict(Counter) for _ in range(5)]
    totals = defaultdict(Counter)
    replies = {}
    forward = work/"forward"
    cold = work/"cold"
    for key in (*arms,"actions"):
        require((forward/key).read_bytes()==(cold/key).read_bytes(),"restart")
        if key!="actions":
            replies[key] = iter_unpack(">IQ",(forward/key).read_bytes())
    seen = (work/"inputs").read_bytes().splitlines()
    logs = (forward/"actions").read_bytes().splitlines()
    require(len(seen)==len(logs)==50,"length")
    for i,(obs,confirm) in enumerate(zip(seen,logs,strict=True)):
        w,g = divmod(i,10)
        q = json.loads(obs)
        actions = json.loads(confirm)
        subjects = list(range(g+1,371,10))
        window = 28*w
        caches = [[j,*c[j][window:window+28]] for j in subjects]
        require(q==dict(sequence=i,cache=caches) and actions["sequence"]==i,"observation")
        prices_and_cuts = [[j,*terms[j]] for j in subjects]
        entry = training["training"][g]
        require(entry["prices_and_cuts"]==prices_and_cuts,"threshold")
        design = [columns(r[1:],c[r[0]][:window],terms[r[0]][0]) for r in caches]
        require(set(actions["scores"])==set(FIXED) and set(actions["bits"])==set(arms),"arms")
        expected = scores(design,root,g,entry)
        routed = deployed(entry,training["k"])
        require(actions["scores"]==expected,"predictions")
        for k,col in enumerate(subjects):
            p,h = terms[col]
            x = caches[k][1:]
            y = c[col][window+28:window+56]
            b = base_bits(x,h)
            parent,_ = cost(x,y,p,b)
            err = [abs(v-t) for v,t in zip(x,y,strict=True)]
            # Earliest first on oracle ties, the score and hits are tie invariant.
            order = sorted(range(28),key=err.__getitem__,reverse=True)
            oracle = [int(j in order[:sum(b)]) for j in range(28)]
            best,_ = cost(x,y,p,oracle)
            for name in (*arms,"oracle"):
                if name=="oracle":
                    bits = oracle
                else:
                    bits = b if name=="parent" else choose(expected[routed.get(name,name)][k],b)
                    observed = actions["bits"][name][k]
                    require(all(type(v)==int for v in observed) and bits==observed,"selection")
                    for j,v in enumerate(bits):
                        if v:
                            require(next(replies[name],None)==((i*37+k)*28+j,y[j]),"read")
                require(sum(bits)==sum(b),"quota")
                amount,hits = cost(x,y,p,bits)
                require(best<=amount,"unreachable")
                stats = dict(reads=sum(bits),loss=amount,hits=hits)
                by_group[g][name].update(stats)
                by_week[w][name].update(stats)
                totals[name].update(stats)
                changes = sum(v>old for v,old in zip(bits,b,strict=True))
                totals[name].update(better=int(amount<parent),worse=int(amount>parent),
                                    swaps=changes,changed=int(changes>0))
    require(all(next(v,None) is None for v in replies.values()),"extra response")
    return dict(total=totals,groups=by_group,weeks=by_week,wave=wave,training=freeze,
                weekly_choices=1850*len(arms),scores=51800*len(FIXED),reloaded=True,
                traces={k:fingerprint(forward/k) for k in ("actions",*arms)})


if __name__=="__main__":
    result = review(*map(Path,sys.argv[1:4]),int(sys.argv[4]),sys.argv[5])
    print(json.dumps(result,indent=2,sort_keys=True))
