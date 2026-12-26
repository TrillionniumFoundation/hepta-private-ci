"""Second fitting path using only the original retention A and B records."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from exchangeable_verify import panel,rows
from household_freeze import refit
from retention_check import FIXED,raw_table
from retention_referee import commitment
from weekly_frozen import encode
from weekly_verify import HERE,base_bits,choose,cost,prices,require,fingerprint,read_json

ARMS = "GHQJFL"


def audit(root,w,g,a,b,terms,prior,reports):
    ids = list(range(g+1,371,10))
    x,left = panel(a,ids,terms,4)
    y,right = panel(b,ids,terms,3)
    weights = [v[-1]+1 for v in left+right]
    target = np.array([[t/(28*p+sum(d)) for t in d] for _,_,p,_,d,_ in left+right])
    centered = (target-target.mean(axis=1,keepdims=True)+1)/2
    frozen = prior["search"]
    tape = {}
    for view in FIXED:
        reg = refit(x[view],target[:148].flatten(),g)
        require(sha256(encode(reg)).hexdigest()==prior["initial"][view],"A model")
        pred = reg.predict(y[view]).reshape(37,3,28)
        losses = []
        for j in range(3 if view in frozen["accepted"] else 2):
            for i,col in enumerate(ids):
                p,h = terms[col]
                old,truth = b[col][28*j:28*j+28],b[col][28*j+28:28*j+56]
                rank = [round(float(t)*10**6) for t in pred[i,j]]
                losses.append(cost(old,truth,p,choose(rank,base_bits(old,h)))[0])
        tape[view] = losses
    for name,size,fee in frozen["evaluated"]:
        require(size in (37,74),"GEPA size")
        block = tape[name][:74] if size==74 else tape[name][74:]
        require(len(block)==size and sum(block)==fee,"GEPA score")
    winner = frozen["gepa"]
    search = dict(start="old",winner=winner,calls=frozen["calls"],accepted=frozen["accepted"],
                  parents=frozen["proposals"],log=frozen["evaluated"],digest=frozen["trace"])
    tape = {v:z[:74] for v,z in tape.items()}
    risk = {v:[sum((72 if j%37==h else 2)*x for j,x in enumerate(r))
               for h in range(37)] for v,r in tape.items()}
    chosen = [min(FIXED,key=lambda v:(risk[v][i],v!=winner)) for i in range(37)]
    record = dict(group=g,gepa=winner,chosen=chosen,modified=sum(s!=winner for s in chosen),
                  search=search["digest"],calls=search["calls"],weights=commitment(weights))
    for arm in ARMS:
        entry = reports[arm]["groups"][g]
        fixed = arm in "FL"
        mixed = arm in "HJ"
        use = arm in "QJ"
        single = {"F":"flat","L":"slow"}.get(arm,winner)
        views = chosen if mixed else [single]*37
        require(entry["group"]==g and entry["seed"]==32150+g,"group")
        require(entry["prices"]==[[c,*terms[c]] for c in ids],"thresholds")
        require(entry["initial"]==({} if fixed else prior["initial"]),"initial")
        require(entry["search"]==(None if fixed else search),"full trace")
        require(entry["panel"]==(None if fixed else commitment(tape)),"observed entries")
        require(entry["views"]==views and entry["risks"]==(commitment(risk) if mixed else None),"route")
        require(entry["weights"]==commitment(weights if use else []),"weekly load")
        design = np.vstack((rows(x,views,4),rows(y,views,3)))
        require(entry["features"]==sha256(design.astype("<f4").tobytes()).hexdigest(),"design")
        reg = ExtraTreesRegressor(n_estimators=48,n_jobs=1,max_features=0.75,
                                  random_state=32150+g,min_samples_leaf=12)
        reg.fit(design,(centered if use else target).flatten(),sample_weight=np.repeat(weights,28) if use else None)
        raw = encode(reg)
        require(sha256(raw).hexdigest()==entry["artifact"] and len(raw)==entry["size"],"refit")
        require(raw==(root/(str(w)+arm)/f"group{g}").read_bytes(),"model bytes")
        if arm in "GFL":
            require(entry["artifact"]==prior["files"][single]["sha256"],"prior parameters")
        record[arm] = entry["artifact"]
    return record


def freeze(root,parts):
    result = {}
    for w in range(3):
        prior = read_json(f"retention_fit{w}.json")
        a,b = raw_table(parts,w,"A",140),raw_table(parts,w,"B",112)
        terms = prices(a)
        reports = {}
        pins = {}
        for name in ARMS:
            key = str(w)+name
            path = root/f"{key}.train.json"
            rec = json.loads(path.read_bytes())
            pins[name] = fingerprint(path)
            search = name not in "FL"
            require((rec["wave"],rec["arm"],rec["trees"])==(w,name,[2880*search,480]),"schedule")
            require(rec["gepa"]==(prior["package"] if search else None),"GEPA")
            require(rec["metric_calls"]==search*prior["metric_calls"],"bills")
            expected = {"rank":28*rec["metric_calls"]} if search else {}
            if name in "HJ":
                expected["risk"] = 2220
            if name in "QJ":
                expected["weight"] = 2590
            require(rec["native"]==expected and len(rec["groups"])==10,"calls")
            require(all(fingerprint(HERE/k)==v for k,v in rec["frozen"].items()),"source")
            require(all(rec[k]==prior[k] for k in ("numpy","sklearn")),"environment")
            reports[name] = rec
        require(all(rec["frozen"]==reports["G"]["frozen"] for rec in reports.values()),"common source")
        records = [audit(root,w,i,a,b,terms,v,reports) for i,v in enumerate(prior["training"])]
        result[str(w)] = dict(reports=pins,records=records,modified=sum(r["modified"] for r in records),
                              calls=sum(v["calls"] for v in records),prior=fingerprint(HERE/f"retention_fit{w}.json"))
    return result


if __name__=="__main__":
    print(json.dumps(freeze(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
