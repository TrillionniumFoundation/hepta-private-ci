"""Reparse disclosed records, refit all variants and independently check the bound on every week."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from coverage_check import raw_table
from retention_referee import commitment,features
from weekly_frozen import encode
from weekly_verify import HERE,base_bits,choose,cost,prices,read_json,require,fingerprint


def panel(source,ids,terms,width):
    detail = features(source,ids,width,terms)
    out = []
    for h in ids:
        p,cut = terms[h]
        for i in range(0,width*28,28):
            x = source[h][i:i+28]
            y = source[h][i+28:i+56]
            ref = base_bits(x,cut)
            other = sum(1-t for t in ref)
            swaps = min(other,sum(ref))
            losses = [abs(a-b) for a,b in zip(x,y,strict=True)]
            out.append((x,y,p,ref,losses,swaps))
    return detail,out


def rows(matrix,names,n):
    return np.vstack([matrix[v].reshape(37,n*28,35)[j] for j,v in enumerate(names)])


def run(parts):
    base = read_json("exchangeable_trials.json")
    freeze = read_json("household_fits.json")
    require(fingerprint(HERE/"household_fits.json")==base["fits"],"commit")
    calls = fits = active = 0
    for w in range(3):
        a,b,c = [raw_table(parts,w,k,n) for k,n in [("A",140),("B",112),("C",168)]]
        terms = prices(a)
        for g,item in enumerate(freeze[str(w)]["records"]):
            record = base["groups"][10*w+g]
            require((w,g)==(record["wave"],record["group"]),"case")
            ids = list(range(1+g,371,10))
            x,left = panel(a,ids,terms,4)
            y,right = panel(b,ids,terms,3)
            z,validation = panel(c,ids,terms,5)
            weights = [q[-1]+1 for q in left+right]
            require(sorted(Counter(weights).items())==list(map(tuple,record["weight_counts"])),"weights")
            target = np.array([[t/(28*p+sum(d)) for t in d] for _,_,p,_,d,_ in left+right])
            centered = (target-target.mean(axis=1,keepdims=True)+1)/2
            images = {}
            tape = sha256()
            for prefix,names in [("G",[item["gepa"]]*37),("H",item["chosen"]),("flat",["flat"]*37)]:
                train = np.vstack((rows(x,names,4),rows(y,names,3)))
                test = rows(z,names,5)
                for name,labels,use in [("original",target,False),("weight",target,True),
                                        ("center",centered,False),("both",centered,True)]:
                    tag = prefix+"_"+name
                    learner = ExtraTreesRegressor(n_estimators=48,n_jobs=1,max_features=0.75,
                                                  random_state=32150+g,min_samples_leaf=12)
                    learner.fit(train,labels.flatten(),sample_weight=np.repeat(weights,28) if use else None)
                    fits += 1
                    images[tag] = sha256(encode(learner)).hexdigest()
                    predicted = learner.predict(test).reshape(-1,28)
                    result = Counter()
                    for row,(old,true,p,ref,d,m) in zip(predicted,validation,strict=True):
                        est = [round(float(v)*10**6) for v in row]
                        bits = choose(est,ref)
                        fee,hits = cost(old,true,p,bits)
                        result.update(reads=sum(bits),loss=fee,hits=hits)
                        tape.update(bytes(bits))
                        best = choose(d,ref)
                        objective = cost(old,true,p,best)[0]
                        raw = sum((a-b)*v for a,b,v in zip(best,bits,d,strict=True))
                        den = 28*p+sum(d)
                        require(0<=fee-objective and abs((fee-objective)*den-raw*10**6)<den,"truncation")
                        # Compute centred residuals as 28 times their deviation from the sample average.
                        diff = [t*10**6-den*(r if labels is target else 2*r-10**6)
                                for t,r in zip(d,est,strict=True)]
                        center = sum(diff)
                        l2 = sum((28*v-center)**2 for v in diff)
                        require((28*raw*10**6)**2<=2*m*l2,"loss bound")
                        calls += 1
                        active += m!=0
                    require(result==record["results"][tag],"summary")
            require(commitment(images)==record["images"] and tape.hexdigest()==record["actions"],"fit and rank")
    require(fits==base["refits"] and calls==base["weeks"] and calls*28==base["native_ranks"],"counts")
    return dict(refits=fits,actions=calls*28,certificates=calls,active=active,
                trial=fingerprint(HERE/"exchangeable_trials.json"))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
