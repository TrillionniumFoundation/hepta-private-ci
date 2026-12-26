"""Verify all paid choices independently of the London actor and host."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from pathlib import Path
from struct import iter_unpack,unpack_from
import sys

import numpy as np

from weekly_verify import (HERE,base_bits,choose,construct,cost,fingerprint,prices,
                           read_json,require)

METHODS = ("D","R","M0","M1","M2","M3","M4","M5")


def raw_table(folder,wave,phase,n):
    key = f"{wave}-{phase}"
    path = folder/key
    require(fingerprint(path)==read_json("london_index.json")["pieces"][key],"part")
    rows = path.read_text(encoding="ascii").splitlines()
    require(len(rows)==370,"households")
    def convert(raw):
        q = Fraction(raw)
        require(q>=0,"negative load")
        return int(q*1000+Fraction(1,2))
    result = {j:[convert(x) for x in row.split(",")] for j,row in enumerate(rows,1)}
    require(all(len(v)==n for v in result.values()),"observations")
    return result


def leaves(name,data,folder,g,descriptor):
    # Decode through struct, then step the 48 trees together with absolute indices.
    image = folder/f"{g}-{name}.nodes"
    raw = image.read_bytes()
    require(len(raw)==descriptor["bytes"] and fingerprint(image)==descriptor["sha256"],"params")
    widths = unpack_from("<48I",raw)
    origins = np.cumsum((0,*widths[:-1]))
    cells = np.array(list(iter_unpack("<iiidd",raw[192:])))
    require(sum(widths)==len(cells),"nodes")
    ids = np.repeat(origins,widths)
    left = cells[:,0].astype(int)
    right = cells[:,1].astype(int)
    col = cells[:,2].astype(int)
    v = data
    require(v.shape[1]==descriptor["width"],"feature count")
    pointers = np.repeat(origins[:,None],len(v),axis=1)
    for _ in range(max(widths)):
        tree,row = np.nonzero(left[pointers]>=0)
        if not len(row):
            break
        at = pointers[tree,row]
        higher = v[row,col[at]].astype(float)>cells[at,3]
        pointers[tree,row] = ids[at]+np.where(higher,right[at],left[at])
    require(np.all(left[pointers]==-1),"unterminated tree")
    return cells[pointers,4]


def order(trees,ids,base,level=None):
    v = trees[ids].sum(axis=0)/len(ids)
    if level is not None:
        v *= level+np.float32(1)
        v /= 1+v
    result = []
    for w,row in enumerate(v.reshape(37,28)):
        est = [int(round(float(x)*1000000)) for x in row]
        rule = sorted(range(28),key=lambda i:(est[i],base[w][i],-i))
        result.append([rule.index(i) for i in range(28)])
    return np.asarray(result,dtype=np.int64)


def integer_scores(design,root,g,entry,base):
    def apply(name):
        return leaves(name,design,root,g,entry["files"][name])
    d = apply("extra_direct")
    r = apply("extra_relative")
    every = list(range(48))
    level = design[:,0]
    heads = {"D":order(d,every,base),"R":order(r,every,base,level)}
    for m in range(6):
        ls = list(range(8*m,8*m+8))
        rest = [i for i in every if i not in ls]
        heads[f"M{m}"] = 7*order(r,ls,base,level)+16*order(d,rest,base)
    return heads


def review(folder,root,work,wave,freeze):
    a = raw_table(folder,wave,"A",140)
    c = raw_table(folder,wave,"C",168)
    terms = prices(a)
    file = f"london_fit{wave}.json"
    training = read_json(file)
    require(fingerprint(HERE/file)==freeze and training["selection"]["wave"]==wave,"freeze")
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
        design = np.concatenate([construct(r[1:],c[r[0]][window-28:window] if w else None,
                                           terms[r[0]][0]) for r in caches])
        require(set(actions["scores"])==set(METHODS) and set(actions["bits"])==set(arms),"arms")
        baseline = [base_bits(row[1:],terms[row[0]][1]) for row in caches]
        expected = integer_scores(design,root,g,entry,baseline)
        for name in METHODS:
            require(actions["scores"][name]==expected[name].tolist(),"prediction "+name+" "+str(i))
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
                    bits = b if name=="parent" else choose(actions["scores"][name][k],b)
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
                weekly_choices=1850*len(arms),scores=414400,reloaded=True,
                traces={k:fingerprint(forward/k) for k in ("actions",*arms)})


if __name__=="__main__":
    result = review(*map(Path,sys.argv[1:4]),int(sys.argv[4]),sys.argv[5])
    print(json.dumps(result,indent=2,sort_keys=True))
