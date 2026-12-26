"""Learn two shared subforests and two role-specific subforests under a common tree budget."""
import json
from pathlib import Path
import sys

import numpy as np
import sklearn

from gram_train import MODELS,SEEDS
from sense_prepare import HERE,check,digest,dump,pin,put
from set_value_fit import descend,export,inputs

PLAN = "19f575e67c1c5e6b8c10819934b0a4abf46bd125195365ccdbc65907313153a0"
ROLES = "LMGP"
PAIRS = ("pool","LM","GM","LP","GP")
HALF = 48
DELTA = 10000


def train(path,out):
    check(digest(HERE/"DIVISION_PLAN.md")==PLAN,"design")
    check(sklearn.__version__=="1.8.0" and np.__version__=="2.3.5","version")
    packet,matrix = inputs(path,"A")
    labels = packet["labels"]
    ids = [k for k,v in enumerate(labels) if v]
    check(len(labels)==380 and len(ids)==261,"sample")
    out.mkdir(mode=0o700)
    info = {}
    for seed in SEEDS:
        for method,family in MODELS.items():
            group = f"{seed}_{method}"
            for letter in ROLES:
                if letter=="P":
                    x,y = matrix[ids],[labels[i] for i in ids]
                else:
                    x,y = matrix,labels
                target = np.asarray([[int(v==0)]+[0 if letter=="G" else (v>>i)&1 for i in range(12)] for v in y])
                offset = DELTA if letter in "MP" else 0
                estimator = family(n_estimators=HALF,max_depth=9,min_samples_leaf=4,max_features=0.7,
                                   bootstrap=False,n_jobs=1,random_state=seed+offset)
                estimator.fit(x,target)
                trees = [export(t,x) for t in estimator.estimators_]
                routing = estimator.apply(x)
                for i,row in enumerate(x.tolist()):
                    check([descend(t,row) for t in trees]==routing[i].tolist(),"training leaf assignment")
                payload = dump(dict(forest=trees,labels=y))
                key = f"{group}_{letter}"
                put(out/key,payload)
                info[key] = dict(model=pin(payload),nodes=sum(len(t["steps"]) for t in trees),
                                 bytes=len(payload),rows=len(y),visits=int(routing.size))
    return dict(design=PLAN,source=digest(Path(__file__)),training=digest(path),fits=info,trees=len(info)*HALF,
                role_visits={s:sum(q["visits"] for k,q in info.items() if k.endswith(s)) for s in ROLES})


if __name__=="__main__":
    print(json.dumps(train(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
