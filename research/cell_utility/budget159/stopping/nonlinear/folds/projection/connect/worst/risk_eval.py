"""Recreate fit records in reversed order before scoring each independent task once."""
import json
import sys
from pathlib import Path
import numpy as np
from risk import fit,HERE,fingerprint,require,sha,write
from scale import counts


def score(panel,reference):
    p,group = panel[0][:2]
    seen = np.zeros(len(group),int)
    predicted = {}
    for _,_,keep,x,params in panel:
        seen[keep] += 1
        for name,w in params.items():
            s = x@w
            require(np.all(np.isfinite(s)))
            predicted.setdefault(name,np.full(len(group),-1))[keep] = s.argmax(axis=1)
    require((seen==1).all() and all((v>=0).all() for v in predicted.values()))
    def results(mask):
        return {k:counts(v[mask],p.y[mask],group[mask]) for k,v in predicted.items()}
    report = dict(all=results(seen==1),sources=[results(p.source==i) for i in range(4)],
                  folds=[results(keep) for _,_,keep,_,_ in panel],
                  digest={k:fingerprint(v) for k,v in predicted.items()})
    for key in ("all","digest"):
        require(report[key]["main"]==reference[key]["main"])
        report[key]["bp"] = reference[key]["bp"]
    for key in ("sources","folds"):
        for a,b in zip(report[key],reference[key],strict=True):
            require(a["main"]==b["main"])
            a["bp"] = b["bp"]
    correct = {k:v==p.y for k,v in predicted.items()}
    perfect = {k:np.bincount(group,weights=~v)==0 for k,v in correct.items()}
    tasks = []
    for i,q in zip(np.unique(p.group),reference["tasks"],strict=True):
        i = int(i)
        mask = p.group==i
        groups = np.unique(group[mask])
        require(q["index"]==i and q["rows"]==mask.sum() and q["trials"]==len(groups))
        row = dict(index=i,rows=q["rows"],trials=q["trials"])
        for key,val,ix in (("steps",correct,mask),("complete",perfect,groups)):
            row[key] = {k:int(v[ix].sum()) for k,v in val.items()}
            require(row[key]["main"]==q[key]["main"])
            row[key]["bp"] = q[key]["bp"]
        tasks.append(row)
    report["tasks"] = tasks
    def compare(base):
        a,b = "max25",base
        delta = {k:report["all"][a][k]-report["all"][b][k] for k in ("exact","correct","selected")}
        ext = report["sources"][3]
        delta["external"] = ext[a]["correct"]-ext[b]["correct"]
        for key in ("steps","complete"):
            differences = np.array([row[key][a]-row[key][b] for row in tasks])
            delta[key] = dict(gain=int(sum(differences>0)),loss=int(sum(differences<0)),
                              best=int(differences.max()),worst=int(differences.min()))
        return delta
    report["comparison"] = rec = {k:compare(k) for k in ("main","mean25","bp")}
    report["pass"] = all(r["exact"]>0 and min(r[k] for k in ("correct","selected","external"))>=0
                         for r in rec.values())
    return report


if __name__=="__main__":
    root,folder = (Path(p).resolve() for p in sys.argv[1:])
    doc,clock,panels = fit(root,folder,True)
    require(doc==json.loads((HERE/"risk.json").read_bytes()))
    original = json.loads((HERE.parent/"connect_eval.json").read_bytes())
    report = dict(pins={k:sha(HERE/k) for k in ("risk.json","risk_eval.py","../connect_eval.json")})
    for k,panel in panels.items():
        report[k] = score(panel,original[k])
        print(k,report[k]["comparison"],flush=True)
    write(root/"risk_eval.json",report)
    write(root/"risk_repeat.json",clock)
