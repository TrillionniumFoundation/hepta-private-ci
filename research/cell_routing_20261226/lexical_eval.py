"""Read only locked fits. Evaluate unknown-service and full-dialogue tradeoffs on a reused split."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from dialogue_data import load,make,fingerprint,record
from dialogue_eval import rates,trials
from dialogue_fit import digest,inputs
from host_eval import compare
from lexical_fit import ARMS,PCG,clock,predict
from prefix import HERE,require

Q = 1<<24
PINS = ("18e561414f6638ac393c0d07901871dc6f3218bc9f4bf13edaf4594d5ac25445","e72745c3d71392af338dd07b29a481866142afa6b1c47144b1879f95a60de01d")


def frozen(root):
    reports = []
    versions = []
    for j,pin in enumerate(PINS,1):
        data = (HERE/f"lexical_fit{j}.json").read_bytes()
        require(sha256(data).hexdigest()==pin,"fit identity")
        doc = json.loads(data)
        doc.pop("ns")
        require(set(doc["methods"])==set(ARMS),"arms")
        for k,identity in doc["code"].items():
            require(sha256((HERE/k).read_bytes()).hexdigest()==identity,"fit code")
        reports.append(doc)
        models = {}
        with np.load(root/f"lex{j}.npz",allow_pickle=False) as archive:
            expected = set()
            for name,m in doc["methods"].items():
                for key,hashes in m["parameters"].items():
                    ids = [f"{name}_{key}_{i}" for i in range(len(hashes))]
                    params = [archive[k] for k in ids]
                    require(digest(params)==hashes,"fit parameters")
                    models[name,key] = params
                    expected.update(ids)
            require(set(archive.files)==expected,"extra keys")
        versions.append(models)
    require(reports[0]==reports[1],"second run")
    return reports[0]["methods"],versions[0]


def certificate(x,y,w):
    # Only binary data, with validated sparse sums fitting in int64.
    require(x.has_canonical_format and x.dtype==np.int64 and np.all(x.data==1),"sparse binary")
    require(w.ndim==1 and np.isfinite(w).all() and np.max(np.abs(w))<1000,"weights")
    code = np.rint(w*Q).astype(np.int64)
    peak = int(np.max(np.abs(code)))
    entry = int(np.diff(x.indptr).max())*peak+Q
    grad = entry*len(y)+4*peak
    require(grad<2**63,"int64")
    err = x@code-Q*y.astype(np.int64)
    r = x.T@err+4*code
    norm = lambda arr:sum(int(t)**2 for t in arr)
    objective = F(norm(err)+4*norm(code),2*Q*Q)
    gap = F(norm(r),8*Q*Q)
    relative = gap/(objective-gap) if gap<objective else None
    return code,dict(code_digest=sha256(code.astype("<i8").tobytes()).hexdigest(),limit=grad,
                     objective=str(objective),gap=str(gap),
                     relative=None if relative is None else str(relative),
                     percent=None if relative is None else 100*float(relative))


def summarize(test,z):
    k = test.known.astype(bool)
    return dict(all=rates(test.y,z),seen=rates(test.y[k],z[k]),unseen=rates(test.y[~k],z[~k]),
                episodes=trials(test.y,z,test.group),digest=sha256(np.packbits(z).tobytes()).hexdigest())


def evaluate(archives,features,sgd,reverse):
    meta,models = frozen(archives)
    train = load(features,"train",inputs()["train"])
    tx = train.wide.astype(np.int64)
    quant = {}
    for name in PCG:
        for key in ("picked","diagnostic"):
            quant[name,key] = certificate(tx,train.y,models[name,key][0])
    test = make(sgd,"test")
    previous = json.loads((HERE/"dialogue_results.json").read_text())
    require(fingerprint(record(test))==previous["inputs"],"test identity")
    x = test.wide.astype(float)
    xi = test.wide.astype(np.int64)
    decisions,ns,methods = {},{},{}
    for name in (ARMS[::-1] if reverse else ARMS):
        picked = meta[name]["chosen"]
        p = models[name,"picked"]
        t = clock()
        pred = predict(name,x,p)>=picked["threshold"]/100
        ns[name] = (clock()-t).tolist()
        decisions[name] = pred
        info = dict(chosen=picked,readout=summarize(test,pred),parameters=sum(a.size for a in p))
        if name in PCG:
            info["integer"] = {}
            for key in ("picked","diagnostic"):
                code,claim = quant[name,key]
                score = xi@code
                require(100*int(np.abs(score).max())<2**63,"threshold")
                z = 100*score>=picked["threshold"]*Q
                y = predict(name,x,models[name,key])>=picked["threshold"]/100
                info["integer"][key] = dict(claim=claim,flip=int((z!=y).sum()),
                                             different_from_selected=int((z!=pred).sum()),
                                             score=summarize(test,z))
        methods[name] = info
    reference = methods["logistic60"]["readout"]["digest"]==previous["methods"]["wide"]["choices"]
    paired = {b:compare(test.y,test.group,decisions["global_mean"],decisions[b],52828)
              for b in ("bp","adam","logistic60","service_mean","diagonal","logistic512")}
    return dict(fits=PINS,logistic60_prior=reference,methods=methods,paired=paired,ns=ns,
                code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in
                      ("lexical_eval.py","host_eval.py","dialogue_eval.py","dialogue_results.json")})


if __name__=="__main__":
    print(json.dumps(evaluate(*(Path(p) for p in sys.argv[1:4]),bool(int(sys.argv[4]))),
                     sort_keys=True,indent=2))
