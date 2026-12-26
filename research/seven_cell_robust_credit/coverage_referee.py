"""Re-fit the first-stage models and reconstruct the two GEPA frontiers and the complete table."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from sklearn.ensemble import ExtraTreesRegressor

from coverage_check import raw_table
from retention_check import FIXED
from retention_referee import commitment,features
from weekly_frozen import encode
from weekly_verify import base_bits,choose,cost,prices,require,HERE


def frontier(report,initial,losses):
    accepted = [initial]
    proposed = [initial]
    def val(s):
        return sum(losses[s][74:])
    def dev(s):
        return sum(losses[s][:74])
    expected = [[initial,37,val(initial)]]
    for p,k in report["parents"]:
        require(p in accepted and k not in proposed,"lineage")
        step = -1 if sum(losses[p][37:74])>sum(losses[p][:37]) else 1
        order = [FIXED[(FIXED.index(p)+t*step)%6] for t in range(1,6)]
        require(k==next(q for q in order if q not in proposed),"proposal")
        proposed.append(k)
        expected.extend([[p,74,dev(p)],[k,74,dev(k)]])
        if dev(k)<dev(p):
            expected.append([k,37,val(k)])
            accepted.append(k)
    require(accepted==report["accepted"] and set(proposed)==set(FIXED),"accepted")
    require(report["log"]==expected and report["start"]==initial,"log")
    require(sum(p[1] for p in expected)==report["calls"],"charges")
    require(report["winner"]==min(accepted,key=val),"winner")


def direct(losses,p):
    result = {}
    for k in FIXED:
        diff = [x-y for x,y in zip(losses[k],losses[p],strict=True)]
        rows = [sum(diff[i::37]) for i in range(37)]
        best = []
        for w in range(3):
            rest = [x-diff[37*w+i] for i,x in enumerate(rows)]
            total = sum(rest)
            best.append(max(total-z for z in [0,*rest]))
        result[k] = [sum(diff),max(best)]
    return result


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
        for w in range(3):
            start = w*28
            for r,j in enumerate(group):
                x = b[j][start:start+28]
                y = b[j][start+28:start+56]
                price,threshold = terms[j]
                rank = [round(float(v)*10**6) for v in pred[r,w]]
                picked = choose(rank,base_bits(x,threshold))
                loss.append(cost(x,y,price,picked)[0])
        losses[key] = loss
    require(commitment(losses)==search["panel"],"complete table")
    frontier(search["G"],"old",losses)
    frontier(search["S"],"slow",losses)
    for key,names in (("P",FIXED),("A0",search["G"]["accepted"])):
        require(search[key]==min([k for k in FIXED if k in names],
                                 key=lambda k:sum(losses[k])),"empirical optimum")
    for start in ("old","slow"):
        costs = direct(losses,start)
        require(costs==search["costs"][start],"removal maximum")
        for u in range(5):
            def objective(k):
                x,y = costs[k]
                return (8-2*u)*x+3*u*y,k!=start
            require(min(FIXED,key=objective)==search["choices"][start][u],"chosen model")
    return dict(G=search["G"]["calls"],S=search["S"]["calls"],full=666,
                identity=int(search["G"]["winner"]==search["choices"]["slow"][2]),
                panel=commitment(losses))


def verify(folder,wave):
    a = raw_table(folder,wave,"A",140)
    b = raw_table(folder,wave,"B",112)
    terms = prices(a)
    desc = (HERE/f"coverage_fit{wave}.json").read_bytes()
    result = json.loads(desc)
    records = [verify_group(a,b,terms,g,group) for g,group in enumerate(result["training"])]
    require(len(records)==10 and all(sum(t[field] for t in records)==result["metric_calls"][field] for field in ("G","S","full")),"size")
    fixed = sum(t["identity"] for t in records)
    return dict(wave=wave,records=records,refits=60,direct_routes=100,
                identical=fixed,strict_win_cap=10-fixed,fit=sha256(desc).hexdigest())


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]),int(sys.argv[2])),sort_keys=True,indent=2))
