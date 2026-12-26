"""Refit from A, reproduce per-household decisions, verify both A+B artifacts without opening C."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from coverage_check import raw_table,FIXED
from retention_referee import commitment,features
from weekly_frozen import encode
from weekly_verify import HERE,base_bits,choose,cost,prices,require,fingerprint


def targets(data,ids,n,terms):
    y = []
    for col in ids:
        for j in range(0,n*28,28):
            row = data[col][j:j+56]
            loss = [abs(a-b) for a,b in zip(row[:28],row[28:],strict=True)]
            scale = 28*terms[col][0]+sum(loss)
            y += [v/scale for v in loss]
    return y


def refit(x,y,g):
    model = ExtraTreesRegressor(n_estimators=48,min_samples_leaf=12,max_features=0.75,
                                random_state=32150+g,n_jobs=1)
    return model.fit(x,y)


def audit(root,w,g,a,b,terms,prior,reports):
    ids = list(range(g+1,371,10))
    seed = 32150+g
    left = features(a,ids,4,terms)
    right = features(b,ids,3,terms)
    target = targets(a,ids,4,terms)
    panel = {}
    names = prior["search"]["G"]
    for view in FIXED:
        reg = refit(left[view],target,g)
        require(sha256(encode(reg)).hexdigest()==prior["initial"][view],"A model")
        pred = reg.predict(right[view]).reshape(37,3,28)
        losses = []
        for start in (0,28):
            for i,col in enumerate(ids):
                p,h = terms[col]
                x = b[col][start:start+28]
                y = b[col][start+28:start+56]
                rank = [round(float(x)*10**6) for x in pred[i,start//28]]
                losses.append(cost(x,y,p,choose(rank,base_bits(x,h)))[0])
        panel[view] = losses
    winner = names["winner"]
    risk = {view:[sum((72 if j%37==h else 2)*v for j,v in enumerate(row))
                  for h in range(37)] for view,row in panel.items()}
    decided = [min(FIXED,key=lambda view:(risk[view][i],view!=winner)) for i in range(37)]
    response = dict(group=g,gepa=winner,chosen=decided,modified=sum(s!=winner for s in decided),
                    search=names["digest"],calls=names["calls"])
    labels = target+targets(b,ids,3,terms)
    for arm in "GH":
        entry = reports[arm]["groups"][g]
        require(entry["group"]==g and entry["seed"]==seed and entry["search"]==names,"GEPA")
        require(entry["prices"]==[[c,*terms[c]] for c in ids] and entry["initial"]==prior["initial"],"A inputs")
        require(entry["panel"]==commitment(panel),"first two weeks")
        views = [winner]*37 if arm=="G" else decided
        require(entry["views"]==views and entry["risks"]==(None if arm=="G" else commitment(risk)),"routes")
        def rows(design,n):
            return np.vstack([design[v].reshape(37,n,35)[i] for i,v in enumerate(views)])
        matrix = np.concatenate([rows(left,112),rows(right,84)],axis=0)
        require(entry["features"]==sha256(matrix.astype("<f4").tobytes()).hexdigest(),"scheduled features")
        image = encode(refit(matrix,labels,g))
        require(sha256(image).hexdigest()==entry["artifact"] and len(image)==entry["size"],"mixed refit")
        require(image==(root/(str(w)+arm)/f"group{g}").read_bytes(),"stored bytes")
        if arm=="G":
            require(entry["artifact"]==prior["files"][winner]["sha256"],"previous deployed model")
        response[arm] = entry["artifact"]
    return response


def freeze(root,parts):
    result = {}
    for wave in range(3):
        prior = json.loads((HERE/f"coverage_fit{wave}.json").read_bytes())
        a,b = raw_table(parts,wave,"A",140),raw_table(parts,wave,"B",112)
        terms = prices(a)
        reports = {}
        pins = {}
        for name in "GH":
            key = str(wave)+name
            path = root/f"{key}.train.json"
            rec = json.loads(path.read_bytes())
            pins[name] = fingerprint(path)
            require(rec["wave"]==wave and rec["arm"]==name and rec["trees"]==[2880,480],"schedule")
            require(rec["gepa"]==prior["package"] and rec["metric_calls"]==prior["metric_calls"]["G"],"external")
            expected = {"rank":28*rec["metric_calls"]}
            if name=="H":
                expected["risks"] = 2220
            require(rec["native"]==expected and len(rec["groups"])==10,"calls")
            require(all(fingerprint(HERE/k)==v for k,v in rec["frozen"].items()),"source")
            reports[name] = rec
        require(reports["G"]["frozen"]==reports["H"]["frozen"],"common source")
        records = [audit(root,wave,i,a,b,terms,v,reports) for i,v in enumerate(prior["training"])]
        result[str(wave)] = dict(reports=pins,records=records,modified=sum(r["modified"] for r in records),
                                 calls=sum(v["calls"] for v in records))
    return result


if __name__=="__main__":
    print(json.dumps(freeze(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
