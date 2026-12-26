"""Aggregate the primary comparison into paired integer error counts."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from edit_input import dataset
from prefix import HERE,require


def count(z,y,g):
    return [int(np.sum(z & (y==0))),int(np.sum(~z & (y==1))),int(len(np.unique(g[z!=y])))]


def main(root,path):
    report = json.loads((HERE/"edit_results.json").read_bytes())
    raw = path.read_bytes()
    require(sha256(raw).hexdigest()==report["receipt"],"native replay")
    fits = [d for d in json.loads(raw) if (d["dim"],d["count"])==(256,32)]
    x,y,g,orders = dataset(root)
    gram = (x@x.T).toarray()
    rows = []
    methods = ["edit","ridge","words","always","never"]
    for i,(o,fit) in enumerate(zip(orders,fits,strict=True)):
        require(fit["order"]==i and not fit["rejected"],"accepted")
        tr = np.concatenate([np.flatnonzero(g==j) for j in o[:32]])
        test = ~np.isin(g,o[:32])
        col = gram[:,tr]
        baseline = col@np.linalg.solve(col[tr]+4*np.eye(len(tr)),y[tr]-.5)>=0
        bits = np.array(fit["decisions"])
        predictions = [(bits&1)>0,(bits&4)>0,baseline,np.ones(len(y),bool),np.zeros(len(y),bool)]
        rows.append([count(p[test],y[test],g[test]) for p in predictions])
    for j,k in enumerate(methods[:-1]):
        m = report["panels"]["256_32"]["scores"][k]
        observed = np.mean(np.array(rows)[:,j,:],axis=0)
        require(np.array_equal(observed,[m["false_call"]["mean"],m["miss"]["mean"],
                                         46-m["perfect"]["mean"]]),"published means")
    print(json.dumps(dict(columns=["false_call","miss","imperfect_dialogues"],methods=methods,
                          positions=230,dialogs=78,held_dialogs=46,counts=rows,
                          receipt=report["receipt"]),separators=(",",":")))


if __name__=="__main__":
    main(*(Path(p) for p in sys.argv[1:]))
