"""Evaluate exactly the previously locked cuts. No testing data are used by split_fit.py."""
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np

from compact import score, batch, development
from prefix import DOMAINS, HERE, TEACHERS, load, require
from split_fit import assemble, cohort, digest, path_leaves, rate, routed
from split_lock import lock


def bits(data):
    require(data.x.shape[1] == 65 and np.all(data.x[:,-1] == 1), "trailing bias")
    return [int(v) for v in np.packbits(data.x[:,:64],axis=1,bitorder="little").copy().view("<u8").ravel()]


def input_panel(d,record,train,dev,test,nodes,params):
    train_idx, _, _ = routed(train,nodes,params)
    gate_x = bits(train)
    model = []
    for i,j in sorted(nodes.items()):
        idx = train_idx[i]
        require(len(idx)==j["n"] and digest(train.sample_keys()[idx].astype("<i8"))==j["key"],
                "training membership")
        probe = []
        if j["bit"]>=0:
            probe = [gate_x[train_idx[2*i+k][0]] for k in range(2)]
        model.append(dict(index=i,probe=probe,w=params[i].ravel().tolist(),
                          **{k:j[k] for k in ("bit","n","key","stats","weight")}))
    cols = json.dumps([d,record["columns"]],separators=(",",":")).encode()
    return dict(name=d,encoder=sha256(cols).hexdigest(),actions=test.actions,nodes=model,
                development=bits(dev),test=bits(test))


def trials(data, pred):
    part = np.array([(int(data.teacher[sl.start]),int(np.array_equal(data.y[sl],pred[sl])))
                    for sl in data.blocks()],dtype=int)
    return [[int(sum(part[:,0]==k)),int(sum(part[part[:,0]==k,1]))] for k in range(4)]


def paired(data, a, b):
    # Match task identifiers across the four teachers within the same domain.
    delta = (data.y==a).astype(int)-(data.y==b).astype(int)
    g = cohort(data)
    draw = np.random.default_rng(52849)
    n = len(g[0])
    require(all(len(k)==n for k in g),"groups")
    resamples = draw.integers(n,size=(4000,n))
    def detail(vals):
        avg = np.asarray(vals)
        return dict(mean=float(avg.mean()), interval=np.quantile(avg[resamples].mean(axis=1),
                    [.025,.975]).tolist(), win=int(sum(avg>0)), loss=int(sum(avg<0)), n=n)
    result = {}
    for c,ids in enumerate(g):
        result[TEACHERS[c]] = detail([delta[x].mean() for x in ids])
    return result


def evaluate(root,d,record,model_folder,export):
    cols, train, dev = development(root,d)
    require(cols==record["columns"] and len(train.y)==record["train"] and
            len(dev.y)==record["development"], "training")
    test = batch(load(root,d,("score",)),cols)
    require(not set(test.group)&(set(train.group)|set(dev.group)), "test isolation")
    nodes = {int(i):v for i,v in record["nodes"].items()}
    with np.load(model_folder/(d+".npz"),allow_pickle=False) as source:
        params = {int(k):source[k] for k in source.files}
    require(set(nodes)==set(params), "set")
    devpos, _, dev_logits = routed(dev,nodes,params)
    require(dev_logits == {int(i):v for i,v in record["pruning"]["readouts"].items()},
            "development logits")
    positions, labels, test_logits = routed(test,nodes,params)
    config = record["pruning"]
    baseline = json.loads((HERE/"compact_results/test.json").read_bytes())[d]
    output, predictions = {}, {}
    for label,code in config["picked"].items():
        pred, cost = assemble(len(test.y),code,positions,labels)
        predictions[label] = pred
        output[label] = dict(code=code,score=score(test,pred),trials=trials(test,pred),
                             read_bits=cost,prediction=digest(pred),correct=int(sum(test.y==pred)),
                             leaves=len(code)+1,values=(len(code)+1)*65*test.actions)
    require(output["root"]["score"]==baseline["direct"]["selected"],"reference head")
    transfer = paired(test,predictions["main"],predictions["root"])
    g = cohort(test)
    budget = {}
    for k,choice in config["budget"].items():
        budget[k] = {}
        for name,code in choice.items():
            pred, effort = assemble(len(test.y),code,positions,labels)
            budget[k][name] = dict(code=code,score=[str(v) for v in rate(test.y==pred,g)],
                                   read_bits=effort)
    comparable = {}
    for i in nodes:
        comparable[i] = dict(dev=[len(devpos[i]),dev_logits[i]],test=[len(positions[i]),test_logits[i]])
    require(sum(len(positions[v]) for v in path_leaves(config["picked"]["full"]))==len(test.y),
            "coverage")
    panel = input_panel(d,record,train,dev,test,nodes,params)
    raw = json.dumps(panel, separators=(",",":")).encode()
    with (export/(d+".json")).open("xb") as f:
        f.write(raw)
    return dict(n=len(test.y),tasks=len(set(test.group)),policies=output,paired=transfer,
                budgets=budget,reference_bp=baseline["full_bp"]["selected"],expected=comparable,
                driver=sha256(raw).hexdigest(),driver_bytes=len(raw))

def main(root,model_folder,export):
    record = lock()
    export.mkdir(mode=0o700)
    values = {d:evaluate(root,d,record[d],model_folder,export) for d in DOMAINS}
    values["pins"] = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in
                      ("split_eval.py","split_lock.py","split_lock.json","split_fit.py")}
    print(json.dumps(values,sort_keys=True,indent=1))


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
