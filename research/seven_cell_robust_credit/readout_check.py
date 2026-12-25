"""Verify the complete disjoint batch set. Only publish compact commitments."""
from collections import Counter
from collections import defaultdict
import json
from pathlib import Path
import sys

from outside_fit import HERE,check,dump,hash_file
from hashlib import sha256
from readout_panel import unpack


def summary(feed,folders):
    packages=[]
    rows=[]
    for folder in folders:
        for path in sorted(folder.glob("*.json")):
            source=path.read_bytes()
            batch=json.loads(source)
            check(0<len(batch)<=24 and int(path.stem)==batch[0]["i"] and dump(batch)==source,"batch")
            packages.append([batch[0]["i"],len(batch),sha256(source).hexdigest()])
            rows.extend(batch)
    cases=unpack(feed)
    rows.sort(key=lambda r:r["i"])
    counts=Counter()
    tested=Counter()
    adopted=[]
    for i,(row,case) in enumerate(zip(rows,cases,strict=True)):
        key,_,_,labels,k,_,adopt,_,_=case
        check((i,key,k,bool(adopt))==(row["i"],row["key"],row["k"],row["update"]),"incomplete replay")
        n=len(labels)
        u=row["probed"]
        check(1<=u<=4097,"rate count")
        target=Counter(M=129,N=32,T=96+n,B=32,C=n,step=31,project=1,fit=31*u,select=32,use=adopt*n)
        check(Counter(row["calls"])==target,"per-source accounting")
        counts.update(target)
        tested[u]+=1
        if adopt:
            adopted.append(key)
    check(len(rows)==773 and len(adopted)==13,"population")
    # Distinct operations may legitimately traverse the same numerical path.
    # Reconcile aliases against the clipped streams instead of requiring all
    # real sources to have unique measurements.
    groups=defaultdict(list)
    for r in rows:
        groups[r["digest"]].append(r["i"])
    aliases=[]
    for ids in groups.values():
        if len(ids)<2:
            continue
        names=[]
        series=[]
        for i in ids:
            key,_,hist,labels,k,base,adopt,_,protocol=cases[i]
            names.append(key)
            series.append(hist+labels)
            check(cases[ids[0]][4:7]==(k,base,adopt) and protocol==cases[ids[0]][8],"aliased fit")
        delta=[i for i,col in enumerate(zip(*series,strict=True)) if len(set(col))>1]
        check(all(len({max(-(8<<24),min(8<<24,v)) for v in col})==1
                  for col in zip(*series,strict=True)),"aliased observations")
        aliases.append(dict(names=names,different=delta))
    for f in ["train","model"]:
        check(len({r[f] for r in rows})==len(rows),"distinct "+f)
    old=json.loads((HERE/"outside_live.json").read_bytes())["preformat"]["rows"]
    indices={case[0]:i for i,case in enumerate(cases)}
    check(all(r["protocol"]==cases[indices[r["key"]]][8].hex() for r in old),"numeric replay")
    # The journal includes actual MEM dispatch time. A fresh run creates
    # new evidence. Compare training digests only when reopening that run.
    shared=sum(r["training"]==rows[indices[r["key"]]]["train"] for r in old)
    stable=sha256(dump([{k:v for k,v in r.items() if k not in ("model","train")} for r in rows])).hexdigest()
    return dict(series=len(rows),unique_numeric=len(groups),aliases=aliases,
                prior_numeric=len(old),prior_same_journal=shared,numeric=stable,
                ordered=sha256(dump(rows)).hexdigest(),adopt=adopted,counts=dict(counts),
                evaluated=sorted(tested.items()),batches=sorted(packages),feed=hash_file(feed),
                scripts={name:hash_file(HERE/name) for name in
                         ("readout_feed.py","readout_panel.py","readout_check.py","outside_fit.py",
                          "outside_hia.py","forecast_hia_peer.py","candidate_peer.py")})


if __name__=="__main__":
    data=summary(Path(sys.argv[1]),list(map(Path,sys.argv[2:])))
    print(json.dumps(data,sort_keys=True,indent=2))
