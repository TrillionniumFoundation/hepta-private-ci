"""Freeze, then evaluate. Set OPENBLAS_NUM_THREADS=1 before launching."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

from pen_cell import PenHead, compile_head, read_rows, self_edit

HERE = Path(__file__).resolve().parent
ALL = ("paired","paired_reset","paired_no_theta","tangents","raw","attention","full")
LOCK = HERE/"PEN_LOCK.json"


def put(p, data):
    with p.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=1,allow_nan=False)
        f.write("\n")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ids():
    return {f:digest(HERE/f) for f in ("PEN_PROTOCOL_ZH.md","stem.py","hia_theta.py",
                                      "pen_cell.py","pen_eval.py","AUDIO_LOCK.json")}


def build(path):
    train, _ = read_rows(path,"fit")
    models, meta = {}, {}
    for arm in ALL:
        p = compile_head(arm,True)
        h, logs = self_edit(p,train)
        models[arm+"_literal"],models[arm] = p,h
        meta[arm] = dict(authored=p.digest(),deployed_research_copy=h.digest(),
                         head_parameters=int(p.w.size+p.b.size),edits=logs)
    return models,meta


def fit_labels_baseline(path,X):
    x,y = read_rows(path,"fit")
    x = x.reshape(len(x),-1)
    b = np.sum(x*x,axis=1)
    return np.concatenate([y[(2*v.reshape(len(v),-1)@x.T-b).argmax(1)]
                           for v in np.array_split(X,16)])


def evaluate(path,models,split):
    xy,y = read_rows(path,split)
    reps = {}
    predictions = {}
    for key,m in models.items():
        if m.arm not in reps:
            from pen_cell import encode
            reps[m.arm] = encode(xy,m.arm)
        predictions[key] = m.logits_h(reps[m.arm]).argmax(1)
    predictions["xy_supervised_1nn"] = fit_labels_baseline(path,xy)
    correct = predictions["paired"]==y
    table = {}
    for k,v in predictions.items():
        hit = v==y
        cm = np.bincount(10*y+v,minlength=100).reshape(10,10)
        table[k] = dict(n=len(y),correct=int(hit.sum()),accuracy=float(hit.mean()),
                        recall=(cm.diagonal()/cm.sum(1)).tolist(),
                        primary_only=int((correct&~hit).sum()),control_only=int((hit&~correct).sum()),
                        prediction_sha256=hashlib.sha256(v.astype("u1").tobytes()).hexdigest())
    h = models["paired"]
    x = xy[:32]
    hia = h.logits(x,"hia48")
    ref = h.logits(x)
    gate = all(table[k]["correct"]<int(correct.sum()) for k in ALL[1:6])
    return dict(subset=split,primary="paired",results=table,beats_five_controls=gate,
                hia48=dict(n=len(x),max_logit_error=float(abs(hia-ref).max()),
                           agreements=int((hia.argmax(1)==ref.argmax(1)).sum())),
                numpy=np.__version__,source_hashes=ids())


def main(phase,path,out):
    out.mkdir(parents=True,exist_ok=True)
    if phase not in ("freeze","replay"):
        raise ValueError("expected freeze or replay")
    if phase=="replay":
        lock = json.loads(LOCK.read_text())
        if lock["sources"]!=ids():
            raise RuntimeError("source identity changed")
    models,meta = build(path)
    if phase=="freeze":
        put(LOCK,dict(sources=ids(),heads=meta,numpy=np.__version__,test_opened=False))
        put(HERE/"PEN_DEV.json",evaluate(path,models,"validation"))
    else:
        if lock["heads"]!=meta:
            raise RuntimeError("head identity or edit history changed before test")
        answers = evaluate(path,models,"test")
        put(out/"PEN_TEST.json",answers)
        print({a:r["correct"] for a,r in answers["results"].items()})
    for name in ("paired","paired_literal"):
        cp = out/(name+".npz")
        if cp.exists():
            raise FileExistsError(cp)
        m = models[name]
        m.export(cp)
        if PenHead.load(cp).digest()!=m.digest():
            raise RuntimeError("checkpoint mismatch")


if __name__=="__main__":
    main(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
