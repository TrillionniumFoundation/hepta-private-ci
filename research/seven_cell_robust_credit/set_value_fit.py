"""Export numeric trees, leaf memberships and linear predictors. No executable serialization."""
from collections import Counter,defaultdict
import json
from math import floor,fsum
from pathlib import Path
import sys
import warnings

import numpy as np
import scipy
import sklearn
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from set_value_cases import PLAN
from set_value_math import MASS,Q,TREES
from sense_prepare import HERE,check,digest,dump,pin,put


def inputs(path,phase):
    stamp = json.loads((HERE/f"set_value_input_{phase}.json").read_bytes())
    check(digest(path)==stamp["packet"] and stamp["phase"]==phase and stamp["plan"]==PLAN and
          stamp["code"]==digest(HERE/"set_value_cases.py"),"phase receipt")
    obj = json.loads(path.read_bytes())
    check(set(obj)==({"inputs","labels"} if phase=="A" else {"inputs"}),"no evaluation labels")
    x = np.asarray([c for c,_ in obj["inputs"]],dtype=np.int64)
    check(x.shape==(stamp["sizes"][phase],483) and np.array_equal(x.astype(np.float32),x),"integer features")
    return obj,x


def descend(tree,row):
    i = 0
    for _ in range(10):
        feature,t,left,right = tree["steps"][i]
        if feature==-2:
            return i
        i = left if row[feature]<=t else right
    raise ValueError("depth limit")


def export(estimator,x):
    tree = estimator.tree_
    steps = [[int(f),floor(u),int(l),int(r)] for f,u,l,r in zip(tree.feature,tree.threshold,
             tree.children_left,tree.children_right,strict=True)]
    leaves = defaultdict(list)
    for i,v in enumerate(estimator.apply(x)):
        leaves[str(v)].append(i)
    check(min(map(len,leaves.values()))>=4 and tree.max_depth<=9,"forest shape")
    return dict(steps=steps,leaves=dict(leaves))


def posterior(model,x):
    labels = model["labels"]
    law = Counter()
    indices = []
    raw = [0.0]*12
    for tree in model["forest"]:
        i = descend(tree,x)
        indices.append(i)
        ids = tree["leaves"][str(i)]
        n = len(ids)
        per,carry = divmod(Q,n)
        counts = Counter()
        for j,idx in enumerate(ids):
            y = labels[idx]
            law[y] += per+int(j<carry)
            counts[y] += 1
        for bit in range(12):
            raw[bit] += sum(weight for y,weight in counts.items() if y&(1<<bit))/n
    check(sum(law.values())==MASS,"probability mass")
    return dict(law=dict(law),leaves=indices,means=[p/TREES for p in raw])


def linear(model,x):
    z = [(f-m)/std for f,m,std in zip(x,model["mean"],model["scale"],strict=True)]
    answers = []
    for entry in model["fits"]:
        if "constant" in entry:
            answers.append(entry["constant"])
        else:
            ans = fsum(w*u for w,u in zip(z,entry["coef"],strict=True))+entry["bias"]
            answers.append(int(ans>0))
    return answers


def train(path,out):
    check(sklearn.__version__=="1.8.0" and np.__version__=="2.3.5" and scipy.__version__=="1.17.0",
          "version")
    obj,x = inputs(path,"A")
    labels = obj["labels"]
    targets = np.array([[int(v==0)]+[int(bool(v&(1<<k))) for k in range(12)] for v in labels])
    check(len(labels)==len(x)==380 and np.max(labels)<4096,"training extent")
    forest = ExtraTreesRegressor(n_estimators=TREES,max_depth=9,min_samples_leaf=4,max_features=0.7,
             bootstrap=False,n_jobs=1,random_state=731)
    forest.fit(x,targets)
    trees = [export(t,x) for t in forest.estimators_]
    transformed = StandardScaler()
    z = transformed.fit_transform(x)
    fits,expect = [],[]
    with warnings.catch_warnings():
        warnings.simplefilter("error",ConvergenceWarning)
        for column in targets[:,1:].T:
            if np.min(column)==np.max(column):
                fits.append(dict(constant=int(column[0])))
                expect.append(column)
                continue
            lr = LogisticRegression(C=1.0,max_iter=1000,solver="lbfgs",random_state=731)
            lr.fit(z,column)
            fits.append(dict(coef=lr.coef_[0].tolist(),bias=float(lr.intercept_[0]),iterations=int(lr.n_iter_[0])))
            expect.append(lr.predict(z))
    model = dict(forest=trees,labels=labels,fits=fits,mean=transformed.mean_.tolist(),scale=transformed.scale_.tolist())
    nodes = forest.apply(x)
    predicted = forest.predict(x)
    bit = np.asarray(expect).T
    for i,row in enumerate(x.tolist()):
        posterior_i = posterior(model,row)
        check(posterior_i["leaves"]==nodes[i].tolist(),"exported traversal")
        check(np.array_equal(posterior_i["means"],predicted[i,1:]),"leaf means")
        check(linear(model,row)==bit[i].tolist(),"linear export")
    wire = dump(model)
    put(out,wire)
    return dict(plan=PLAN,code=digest(HERE/"set_value_fit.py"),training=digest(HERE/"set_value_input_A.json"),
        versions=[np.__version__,scipy.__version__,sklearn.__version__],
        n=len(x),features=x.shape[1],trees=len(trees),nodes=sum(len(t["steps"]) for t in trees),
        leaves=sum(len(t["leaves"]) for t in trees),visits=int(nodes.size),linear_checks=int(bit.size),
        linear_fits=sum("coef" in f for f in fits),iterations=[f.get("iterations",0) for f in fits],
        classes=Counter(v.bit_count() for v in labels),model=pin(wire),bytes=len(wire),
        topology=pin(dump(trees)),routes=pin(dump(nodes.tolist())))


if __name__=="__main__":
    print(json.dumps(train(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
