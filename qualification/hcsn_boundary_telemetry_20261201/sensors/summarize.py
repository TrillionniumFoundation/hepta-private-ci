"""Pool by participant, with every subject and model checkpoint available separately."""
import json
import gzip
import sys
from pathlib import Path
import numpy as np
from sklearn.metrics import balanced_accuracy_score


def main(directory):
    rows={}
    wall={}
    dataset=[]
    for p in sorted(directory.glob("fold*.json")) or sorted(directory.glob("fold*.json.gz")):
        raw=p.read_bytes()
        fold=json.loads(gzip.decompress(raw) if p.suffix==".gz" else raw)
        dataset.append(dict(test=fold["test"],counts=fold["counts"],validation=fold["validation"]))
        y=np.array(fold["truth"])
        s=np.array(fold["subjects"])
        for k,m in fold["baselines"].items():
            for mode,result in m["target"].items():
                put(rows,(k,"fixed",mode),s,y,result)
            wall.setdefault(k,[]).append(m["fit_seconds"])
        for model in fold["models"]:
            name=model["name"]
            for ck in model["checkpoints"]:
                tags=ck["tags"]+(["selected"] if ck["step"]==model["selected"] else [])
                for tag in tags:
                    for mode,result in ck["target"].items():
                        put(rows,(name,tag,mode),s,y,result)
                    wall.setdefault(name+"__"+tag,[]).append(ck["elapsed"])
    assert sorted(i for d in dataset for i in d["test"])==list(range(1,11))
    out={"folds":dataset,"measurements":{},"paired_native_minus":{"interpretation":
         "pointwise descriptive participant bootstrap, fixed five splits and seeds; folds share training subjects"}}
    for (model,tag,mode),r in sorted(rows.items()):
        r=sorted(r)
        assert [p[0] for p in r]==list(range(1,11))
        out["measurements"]["/".join((model,tag,mode))]=dict(
            mean_accuracy=float(np.mean([p[1] for p in r])),mean_balanced=float(np.mean([p[2] for p in r])),
            per_subject_accuracy=[p[1] for p in r],per_subject_balanced=[p[2] for p in r])
    for model in ("generic","lif","attention","ridge","rbf","frozen-native","frozen-generic"):
        arm="selected" if model in ("generic","lif","attention") else "fixed"
        a=out["measurements"]["native/selected/all"]["per_subject_accuracy"]
        b=out["measurements"][model+"/"+arm+"/all"]["per_subject_accuracy"]
        d=np.array(a)-b
        rng=np.random.default_rng(1237)
        buf=d[rng.integers(10,size=(30000,10))].mean(1)
        out["paired_native_minus"][model]={"mean":float(d.mean()),"interval":np.quantile(buf,[.025,.975]).tolist(),
                                          "wins":int((d>0).sum()),"ties":int((d==0).sum()),"loss":int((d<0).sum())}
    out["fit_times"]=wall
    return out


def put(rows,key,s,y,result):
    pred=np.array(result["predictions"])
    assert len(y)==len(pred)
    arr=rows.setdefault(key,[])
    for subject in np.unique(s):
        mask=s==subject
        ok=int((y[mask]==pred[mask]).sum())
        ba=float(balanced_accuracy_score(y[mask],pred[mask]))
        assert ok==result["scores"][str(subject)]["correct"]
        arr.append((int(subject),ok/int(mask.sum()),ba))


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),indent=2,allow_nan=False))
