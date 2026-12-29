"""Frozen zero-tuning transfer evaluation. Models receive only symbol histories."""
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys
import tarfile
import time
import numpy as np
from suffix_inputs import ARCHIVE,LANG,HELD,SIZES,body,check,normalize,sha
from tree_panel import train
from tree_score import load_panel,matrices,METRICS
from tree_fit import levels
from tree_mix import Bank
from tree_context import ARMS,fit
from tree_context_score import run
from tree_context_trial import reduce
from tree_native_trial import store


REVIEWED = {
    "suffix_inputs.py": "c5e7207ab25259f3d44576f28045a038947f4492401fdab6b5f637a58b3e8544",
    "suffix_train.py": "470963da0a853464fa2289983dc36af5ca99ba78dc9db78018a297251f299312",
    "tree_fit.py": "0ea86a188e085b65224f34107ae09ca7c7780ab62a9f3c27a48436075f0ddbf6",
    "tree_score.py": "c7cee0d1cf754476a59b5f921c957a4bf6d2564cab81e61deae8e973892a77e9",
    "tree_panel.py": "fb62a13a1f0ef30075d74908c97b7d5318e7a1d572f6bbbe6aa685b6b16895e0",
    "tree_mix.py": "5634d3e27d2fedbfd5124d0757f1738b47ba06dfed3af91d6e86244ebfdd3724",
    "tree_context.py": "13ff308bb44352543460e710e2d3c842984598433db56ad8fd535ad6a87bfcaf",
    "tree_context_score.py": "f7143350c42180875e295435d3ed902b7fbf9379b748479aff73d1688eaeee02",
    "tree_context_trial.py": "a4cca7d0fa2a9dfa907468dda6c6b9ce3b5b24265e2dc15622edd47dcf3e450b",
    "tree_context_uncertainty.py": "c99425e559a137a7d96b8e29c514a9c88008804b90199463a0892fbf8007b1f7",
    "tree_context_repeat.py": "bd1e867142788d0a26cc280ed79d90f1a7fb34933d0f58c969e7de0fcac442ae"
}
NEW = ("sv-SE","nb-NO","af-ZA")
LOCALES = LANG+NEW
PRIMARY = ("joint8S","KD")


def check_code():
    for path,pin in REVIEWED.items():
        spec = importlib.util.find_spec(Path(path).stem)
        check(spec and spec.origin and sha(Path(spec.origin).read_bytes())==pin,path)


def collect(archive):
    check(sha(Path(archive).read_bytes())==ARCHIVE,"archive")
    items = {}
    with tarfile.open(archive,"r:gz") as src:
        for j,lang in enumerate(LOCALES):
            seen = set()
            for line in src.extractfile(f"1.0/data/{lang}.jsonl"):
                r = json.loads(line)
                if r["partition"]!="test":
                    continue
                key = int(r["id"])
                check(key not in seen and r["locale"]==lang,"id")
                seen.add(key)
                scenario,row = items.setdefault(key,(r["scenario"],[]))
                check(scenario==r["scenario"] and len(row)==j,"order")
                row.append(normalize(r["utt"]))
            check(len(items)==len(seen)>0,"parallel ids")
    return items


def select(items,exclude):
    seen = set(exclude)
    keep,discard = [],Counter()
    for key in sorted(items,key=lambda i:(sha(("context-transfer-v1/"+str(i)).encode()),i)):
        scenario,seq = items[key]
        check(len(seq)==6,"locales")
        if min(map(len,seq))<16:
            discard["short"] += 1
        elif any(s in seen for s in seq):
            discard["duplicate"] += 1
        else:
            keep.append([key,scenario,[s.hex() for s in seq]])
            seen.update(seq)
    return keep,discard


def open_test(archive,source,dev):
    _,previous = load_panel(dev)
    exclude = set(previous).union(*source.values())
    data = collect(archive)
    rows,discard = select(data,exclude)
    scenarios = Counter(name for key,name,words in rows)
    check(len(scenarios)==18 and all(scenarios[h]>0 for h in HELD),"coverage")
    check(len(rows)+sum(discard.values())==len(data),"balance")
    held = np.array([scenario in HELD for key,scenario,words in rows])
    texts = [bytes.fromhex(s) for key,scenario,words in rows for s in words]
    receipt = dict(panel=sha(body(rows)),archive=ARCHIVE,locales=LOCALES,
                   total=len(data),discarded=discard,kept=len(rows),scenarios=scenarios,
                   same_id_repeats=sum(len(set(z))<6 for key,s,z in rows),
                   held=int(held.sum()),tokens=sum(len(t)+1 for t in texts))
    return held,texts,receipt


def inspect_locales(final,held):
    result = {}
    for name in PRIMARY+("K11","D"):
        x = final[name].reshape(-1,6,7)
        result[name] = {}
        for label,take in (("known",~held),("held",held)):
            v = x[take]
            stats = {}
            for j,lang in enumerate(LOCALES):
                s = v[:,j]
                stats[lang] = dict(mean=s.mean(axis=0).tolist(),n=len(s),
                                   symbols=int(round(s[:,3].sum()*8)),exact=int(s[:,4].sum()))
            result[name][label] = stats
    return result


def primary_bounds(records,held,trial):
    # Only KD was nominated. The control is not an additional candidate.
    reps,rank = 163840,163636
    check(rank==reps-reps//(40*20),"rank")
    meta = {}
    result = {}
    counts = [0,0,0]
    for i,(tag,which) in enumerate((("known",~held),("held",held))):
        n = int(which.sum())
        scores = np.stack([r["KD"].reshape(-1,6,7)[which] for r in records],axis=2)
        original = records[-1]["joint8S"].reshape(-1,6,7)[which]
        curves = np.stack([scores[:,:3].mean(axis=1),scores[:,3:].mean(axis=1)],axis=1)
        control = np.stack([original[:,:3].mean(axis=1),original[:,3:].mean(axis=1)],axis=1)
        diff = curves[:,:,3]-control
        change = np.diff(curves[:,:,:,:2],axis=2).reshape(n,2,6)
        values = np.concatenate([change,diff[:,:,:2],-diff[:,:,3:5]],axis=2)
        means = np.empty((reps,20))
        seed = 528891+i
        rng = np.random.default_rng(seed)
        for j in range(0,reps,128):
            selected = rng.integers(0,n,size=(128,n))
            hit = np.bincount((selected+np.arange(128)[:,None]*n).ravel(),minlength=128*n)
            means[j:j+128] = hit.reshape(128,n).astype(float)@values.reshape(n,20)/n
            if not j:
                expected = values[selected[0]].mean(axis=0)
                check(np.max(abs(means[0]-expected.reshape(20)))<1e-12,"ID resample")
        upper = np.partition(means,rank-1,axis=0)[rank-1].reshape(2,10)
        meta[tag] = dict(n=n,sha=sha(means.astype("<f8").tobytes()),seed=seed)
        for z,label in enumerate(("train","transfer")):
            group = label+"_"+tag
            raw = trial["curves"][group]
            check(np.max(abs(np.array(raw["KD"])-curves[:,z].mean(axis=0)))<1e-12,"arm")
            check(np.max(abs(np.array(raw["joint8S"][-1])-control[:,z].mean(axis=0)))<1e-12,"control")
            v = upper[z]
            counts[0] += int((v[:6]<0).sum())
            counts[1] += int((v[6:8]<0).sum())
            counts[2] += int((v[8:]<=0).sum())
            result[group] = dict(upper=v.tolist(),mean=values[:,z].mean(axis=0).tolist(),
                                 n_different=(values[:,z]!=0).sum(axis=0).tolist())
    return dict(contrast_count=40,comparisons=counts,pass_all=counts==[24,8,8],
                sample=meta,detail=result,rank=rank,replicates=reps,panel=trial["panel"])


def execute(archive,folder,ref,dev,target):
    check_code()
    root = Path(target)
    root.mkdir()
    source = train(folder)
    held,texts,panel = open_test(archive,source,dev)
    store(root/"panel_summary.json",panel)
    print(panel,flush=True)
    y,lengths = matrices(texts)
    banks,stages,records = [],[],[]
    for n,cells in levels(folder,ref):
        print(n,"fit",flush=True)
        start = time.perf_counter_ns()
        banks.append([Bank(c) for c in cells])
        tables = [fit(source[s][:n],c) for s,c in zip(LANG,cells,strict=True)]
        ready = time.perf_counter_ns()
        scores,generated,proof = run(banks,tables,y,lengths)
        end = time.perf_counter_ns()
        nodes = [[len(level.keys) for level in t] for t in tables]
        del tables
        values = {}
        pairs = {}
        for i,name in enumerate(ARMS):
            v = np.ascontiguousarray(scores[:,i],dtype="<f8")
            raw = v.tobytes()
            with (root/f"{n}-{name}.bin").open("xb") as f:
                f.write(raw)
            pairs[name] = [sha(raw),generated[name]]
            values[name] = v
        item = dict(outputs=pairs,size=n,proof=proof,nodes=nodes,fit_ns=ready-start,score_ns=end-ready)
        stages.append(item)
        records.append(values)
        store(root/f"{n}.json",item)
        print(n,proof,flush=True)
    check([t["size"] for t in stages]==list(SIZES),"all sizes")
    trial = reduce(records,held)
    trial.update(inputs=panel,panel=panel["panel"],code=REVIEWED,
                 metrics=METRICS+("first_six","after_six"),sizes=SIZES,arms=ARMS,
                 stages=stages,locales=inspect_locales(records[-1],held))
    store(root/"tree_transfer.json",trial)
    print(trial["comparison"]["KD"],flush=True)
    out = primary_bounds(records,held,trial)
    # The reference occupies a column for pairing but contributes zero hypotheses.
    out["trial"] = sha(body(trial))
    store(root/"tree_transfer_bounds.json",out)
    print(out["comparisons"])


if __name__=="__main__":
    execute(*sys.argv[1:])
