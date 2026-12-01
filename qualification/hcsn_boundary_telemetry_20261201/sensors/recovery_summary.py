import gzip
import json
import sys
from pathlib import Path
import numpy as np


def summarize(root):
    out={}
    for ds in ("mhealth","har"):
        pooled={}
        for p in sorted(root.glob(ds+"-*.json")) or sorted(root.glob(ds+"-*.json.gz")):
            raw=p.read_bytes()
            d=json.loads(gzip.decompress(raw) if p.suffix==".gz" else raw)
            assert len(d["fits"])==18
            for m in d["fits"]:
                selection=m["selected"]
                for ck in m["states"]:
                    preds=np.array(ck["predictions"])
                    y=np.array(d["truth"])
                    ids=np.array(d["ids"])
                    for tag in [str(ck["step"])]+(["selected"] if ck["step"]==selection else []):
                        key="/".join((m["name"],m["initialization"],tag))
                        pp=pooled.setdefault(key,{"accuracy":[],"balanced":[],"counts":[],"wall":[]})
                        for s in sorted(set(ids)):
                            mask=ids==s
                            score=ck["test_scores"][str(s)]
                            assert int((preds[mask]==y[mask]).sum())==score["correct"]
                            pp["accuracy"].append(score["correct"]/score["n"])
                            pp["balanced"].append(score["balanced"])
                            pp["counts"].append([int(s),score["correct"],score["n"]])
                        pp["wall"].append(ck["fit_seconds"])
        for v in pooled.values():
            v["size"]=len(v["accuracy"])
            v["avg"]=float(np.mean(v["accuracy"]))
            v["mean_balanced"]=float(np.mean(v["balanced"]))
            v["time_median"]=float(np.median(v["wall"]))
        out[ds]=pooled
    return out

if __name__=="__main__":
    print(json.dumps(summarize(Path(sys.argv[1])),indent=2))
