"""Rebuild the A fits independently, then check B acceptance and all deletion choices."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from retention_check import FIXED,LEVELS,columns,raw_table
from weekly_frozen import encode
from weekly_verify import HERE,base_bits,choose,cost,prices,require


def commitment(x):
    raw = (json.dumps(x,separators=(",",":"),sort_keys=True)+"\n").encode()
    return sha256(raw).hexdigest()


def check_choice(panel,accepted,base,k):
    def worst(name):
        delta = np.subtract(panel[name],panel[base])
        # Independent dynamic program. Each household is kept at its difference
        # or omitted using one unit from the deletion allowance.
        scores = [0]*(k+1)
        for d in delta.tolist():
            scores = [scores[0]+d]+[max(scores[i]+d,scores[i-1]) for i in range(1,k+1)]
        return scores[-1]
    return min(accepted,key=lambda s:(worst(s),s!=base))


def features(data,group,width,terms):
    matrix = []
    for j in group:
        for w in range(width):
            i = w*28
            matrix.append(columns(data[j][i:i+28],data[j][:i],terms[j][0]))
    return {s:np.vstack([m[s] for m in matrix]) for s in FIXED}


def verify_group(a,b,terms,g,record):
    group = list(range(g+1,371,10))
    search = record["search"]
    train = features(a,group,4,terms)
    test = features(b,group,3,terms)
    target = []
    for j in group:
        price = terms[j][0]
        for t in range(4):
            i = t*28
            error = [abs(a[j][m]-a[j][m+28]) for m in range(i,i+28)]
            target.extend(v/(sum(error)+28*price) for v in error)
    losses = {}
    for key in FIXED:
        reg = ExtraTreesRegressor(n_estimators=48,min_samples_leaf=12,max_features=0.75,
                                  random_state=32150+g,n_jobs=1)
        reg.fit(train[key],target)
        require(sha256(encode(reg)).hexdigest()==record["initial"][key],"initial fit")
        pred = reg.predict(test[key]).reshape(37,3,28)
        loss = []
        for w in range(3 if key in search["accepted"] else 2):
            start = w*28
            for r,j in enumerate(group):
                x = b[j][start:start+28]
                y = b[j][start+28:start+56]
                price,threshold = terms[j]
                rank = [round(float(v)*10**6) for v in pred[r,w]]
                picked = choose(rank,base_bits(x,threshold))
                loss.append(cost(x,y,price,picked)[0])
        losses[key] = loss
    accepted = ["old"]
    proposed = ["old"]
    def val(s):
        require(len(losses[s])==111,"held back")
        return sum(losses[s][74:])
    def dev(s):
        return sum(losses[s][:74])
    accounts = [["old",37,val("old")]]
    for parent,key in search["proposals"]:
        require(parent in accepted and key not in proposed,"parent or action")
        prev = losses[parent]
        step = -1 if sum(prev[37:74])>sum(prev[:37]) else 1
        sequence = [FIXED[(FIXED.index(parent)+step*t)%6] for t in range(1,6)]
        require(key==next(n for n in sequence if n not in proposed),"proposal")
        proposed.append(key)
        accounts.extend([[parent,74,dev(parent)],[key,74,dev(key)]])
        if dev(key)<dev(parent):
            accepted.append(key)
            accounts.append([key,37,val(key)])
    require(accepted==search["accepted"] and set(proposed)==set(FIXED),"names")
    require(accounts==search["evaluated"],"account scores")
    require(sum(z[1] for z in accounts)==search["calls"],"meter")
    gepa = min(accepted,key=val)
    require(gepa==search["gepa"],"external choice")
    panel = {s:[sum(losses[s][j::37]) for j in range(37)] for s in accepted}
    require(commitment(panel)==search["household_commitment"],"panel")
    for mode,base in (("D","old"),("G",gepa)):
        require([check_choice(panel,accepted,base,k) for k in LEVELS]==search["choices"][mode],
                "dynamic program")
    return dict(accepted=len(panel),evaluations=search["calls"],identity=int(search["H"]==gepa),
                data=commitment(losses))


def verify(folder,wave):
    a = raw_table(folder,wave,"A",140)
    b = raw_table(folder,wave,"B",112)
    terms = prices(a)
    desc = (HERE/f"retention_fit{wave}.json").read_bytes()
    result = json.loads(desc)
    records = [verify_group(a,b,terms,g,group) for g,group in enumerate(result["training"])]
    require(len(records)==10 and sum(t["evaluations"] for t in records)==result["metric_calls"],"size")
    fixed = sum(t["identity"] for t in records)
    return dict(wave=wave,records=records,refits=60,dp_routes=100,
                identical=fixed,strict_win_cap=10-fixed,fit=sha256(desc).hexdigest())


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]),int(sys.argv[2])),sort_keys=True,indent=2))
