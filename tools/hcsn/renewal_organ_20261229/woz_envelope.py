"""Post-score finite envelope. Reference values are used only to measure bounds.
No optimum mask, templates, observed utterances or user states are exported.
"""
import json,sys,re
from pathlib import Path
from hashlib import sha256
from collections import defaultdict,Counter
from itertools import product
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import woz_mask as m
import woz_grade as g

check=m.need
K=m.KEY


def hit(ref,row):
    return ref.keys()==row.keys() and all(row[k] in v for k,v in ref.items())


def record_all(split,root):
    e=m.h.CarryNative()
    groups=[]
    out=[]
    ids=sha256()
    for uid,first,line,prev in m.messages(split,root):
        if first:
            model=m.c.Circuit(e)
            groups.append([])
        parent=model.turn(line,prev)['system']
        proposal=m.suggestion(line,prev,parent,model.context)
        reset=K in parent or bool(re.search(m.c.NEG,m.c.compact(line)))
        if proposal:
            check(not reset,"reset priority")
        groups[-1].append((uid,parent,proposal,reset))
        ids.update(uid.encode())
        out.append(parent)
    tag="extra" if split=="extra" else "previous"
    seal=json.loads((ROOT/f'results/woz_mask_{tag}.json').read_bytes())
    check(m.digest(out)==seal[split]["sha"]["system"] and ids.hexdigest()==seal[split]["uids"],"frozen parent")
    idx=sum((v!=0)<<j for j,v in enumerate(seal["editor"]["coefficients"]))
    return groups,idx,seal[split]["sha"]


def run(split,root):
    events,index,hashes=record_all(split,root)
    entries=m.META["files"] if split=="extra" else g.plan(split)
    refs=g._corpus(root,entries)
    probes={0:"system",255:"fixed",index:"adaptive"}
    check(len(probes)==3,"sealed weights")
    copies={k:[] for k in probes}
    folds=[Counter() for _ in range(256)]
    hist=Counter()
    signatures=defaultdict(Counter)
    for group,dialogue in zip(events,refs,strict=True):
        hist['dialogues']+=1
        carry=[0]*256
        source=set()
        for (uid,parent,proposal,reset),(rid,gold) in zip(group,dialogue,strict=True):
            check(uid==rid,"pairing")
            if reset:
                source.clear()
                carry=[0]*256
            if proposal:
                k,x=proposal
                source.add(str(x))
                for i in range(256):
                    if i>>k&1:
                        carry[i]=x
            passed=hit(gold,parent)
            ext=gold.keys()==parent.keys()|{K} and K not in parent and all(parent[k] in gold[k] for k in parent)
            if gold:
                hist["n"]+=1
                if passed:
                    hist["parent_exact"]+=1
                else:
                    hist["misses"]+=1
                    if ext:
                        hist['repairable_by_arbitrary_missing_number']+=1
                        if source & gold[K]:
                            hist["repairable_by_prior_proposal"]+=1
                signatures[tuple(sorted(parent.items()))][tuple(sorted((k,tuple(sorted(v))) for k,v in gold.items()))]+=1
            for i in copies:
                copies[i].append(dict(parent,**{K:str(carry[i])}) if carry[i] else parent)
            if not any(carry):
                continue
            for i,v in enumerate(carry):
                if not v:
                    continue
                updated=ext and str(v) in gold[K]
                if not gold:
                    folds[i]["empty"]+=1
                elif passed:
                    folds[i]["loss"]+=1
                elif updated:
                    folds[i]["win"]+=1
    for i,n in probes.items():
        check(m.digest(copies[i])==hashes[n],"rollout "+n)
    for f in folds:
        check(f["win"]<=hist["repairable_by_prior_proposal"],"causal limit")
    check(folds[0]=={} and sum(hist[k] for k in ("parent_exact","misses"))==hist["n"],"totals")
    return hist,folds,index,ambiguity(signatures)


def ambiguity(classes):
    # Exact for the unrestricted function from a visible dictionary to one tuple.
    # If reference candidates overlap they can share an exact prediction.
    bound=sum(max(sum(count for r,count in patterns.items()
                      if tuple(v for v,_ in r)==keys and all(x in opts for x,(_,opts) in zip(values,r)))
                  for pattern in patterns
                  for keys in (tuple(k for k,_ in pattern),)
                  for values in product(*(v for _,v in pattern)))
              for patterns in classes.values())
    return dict(distinct_visible_predictions=len(classes),best_arbitrary_remap=bound)


def envelope(folds,i):
    def describe(row):
        return dict(corrected=row["win"],damaged=row["loss"],added_empty_errors=row["empty"],
                    net=row["win"]-row["loss"])
    opt=max(f["win"]-f["loss"] for f in folds)
    safe=[f for f in folds if not f["loss"] and not f["empty"]]
    return dict(adaptive=describe(folds[i]),forced=describe(folds[255]),max_net_nonempty=opt,
                profiles_without_damage=len(safe),max_gain_without_damage=max(f["win"] for f in safe),
                distinct_outcomes=len({tuple(describe(f).values()) for f in folds}))


if __name__=="__main__":
    reports={}
    totals=Counter()
    allfolds=[Counter() for _ in range(256)]
    for split in ("dev","test","extra"):
        hist,folds,i,upper=run(split,Path(sys.argv[1]))
        totals.update(hist)
        reports[split]=dict(hist=hist,readout_only=upper,binary_gates=envelope(folds,i))
        for full,part in zip(allfolds,folds,strict=True):
            full.update(part)
    reports["joint"]=dict(hist=totals,binary_gates=envelope(allfolds,i))
    print(json.dumps(reports,indent=2,sort_keys=True))
