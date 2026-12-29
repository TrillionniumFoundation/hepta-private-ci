"""Historical panel audit. The previously published panels are already known, no new holdout."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from .advisory import METHODS,check,construct,origins,delayed
from .boundary import (effects,wait_terms,by_repo,confidence,band,describe_bins,
                       describe_wait,describe_effect)
from ..brier_guard_20261228 import guard,reduced

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]/"research/hcsn_recovery_20261228"
SOURCE = Path(guard.__file__).resolve().parents[3]/"research"
GUARD = SOURCE/"hcsn_brier_guard_20261228"
PANELS = {"first":SOURCE/"hcsn_online_cell_20261228","second":SOURCE/"hcsn_frequency_transfer_20261228",
          "reserve":GUARD/"reserve"}
LAGS = (0,60,600,3600)
COSTS = (.05,.2,.5)
PRIMARY = (600,.2)
RIVALS = ("compact","cheap_gate","g6")
SEED = 61228511
REPS = 20000
LOCK = ROOT/"freeze.json"


def encode(x):
    return (json.dumps(x,sort_keys=True,allow_nan=False,indent=1)+"\n").encode()


def digest(data):
    return sha256(data).hexdigest()


def freeze():
    from . import boundary,advisory
    files = [ROOT/"FREEZE.md",HERE/"__init__.py",Path(__file__)]
    files += [Path(m.__file__) for m in (guard,reduced,advisory,boundary)]
    sources = {"/".join(p.parts[-3:]):digest(p.read_bytes()) for p in files}
    archives = {}
    for key,base in PANELS.items():
        panel = base/"panel.json"
        card = GUARD/key/"0.1B.json"
        meta = json.loads(card.read_bytes())
        check(digest(panel.read_bytes())==meta["panel"],"panel pin")
        archives[key] = dict(panel=meta["panel"],receipt=digest(card.read_bytes()),archive=meta["artifact_sha256"])
    return encode(dict(files=sources,archives=archives,methods=METHODS,lags=LAGS,costs=COSTS,
                       primary=PRIMARY,contrasts=RIVALS,seed=SEED,replicates=REPS))


def save(path,raw):
    with path.open("xb") as f:
        f.write(raw)
    check(path.read_bytes()==raw,"reread")
    return digest(raw)


def load(bound):
    seen,flows = set(),set()
    parts = []
    for key,path in PANELS.items():
        meta = json.loads((GUARD/key/"0.1B.json").read_bytes())
        data = bound/key/"0.1B.npz"
        check(digest(data.read_bytes())==meta["artifact_sha256"],"wrong archive")
        check(meta["experts"]==["unmodified","inside","compact_mix","no_stem","ema"],"column order")
        with np.load(data,allow_pickle=False) as raw:
            arrays = {k:raw[k] for k in ("events","features","experts","weights")}
        offset = 0
        for obj in json.loads((path/"panel.json").read_bytes()):
            k = (obj["repo"],obj["workflow"])
            ids = set(obj["run_ids"])
            check(k not in flows and not seen.intersection(ids),"repeated records")
            check(len(ids)==len(obj["run_ids"])==len(obj["t"])==len(obj["y"]) and
                  set(obj["y"])<={0,1} and 48<=len(ids)<=128,"stream schema")
            seen.update(ids)
            flows.add(k)
            end = offset+len(ids)-8
            archive = {k:v[offset:end] for k,v in arrays.items()}
            forecasts,use,rows = construct(obj,archive)
            parts.append((key,obj,forecasts,use,rows))
            offset = end
        check(offset==meta["score_count"] and all(len(a)==offset for a in arrays.values()),"archive length")
    return parts


def evaluate(parts,lag,cost,full=False):
    names,streams,aligned = [],[],[]
    used = [0,0,0,0]
    for key,obj,forecasts,use,_ in parts:
        source = origins(obj["t"],lag)
        prob,branch = delayed(forecasts,use,source)
        fresh = source==np.arange(len(source))
        stale = (source>=0)&~fresh
        f = 1-np.array(obj["y"][8:])
        names.append(obj["repo"])
        used = [x+int(y.sum()) for x,y in zip(used,(source<0,fresh,stale,branch),strict=True)]
        streams.append((key,obj,source,prob,branch,f))
        aligned.append(dict(repo=obj["repo"],workflow=obj["workflow"],panel=key,n=len(f),
                            failures=int(f.sum()),cold=int((source<0).sum()),fresh=int(fresh.sum()),
                            stale=int(stale.sum()),routed=int(branch.sum())))
    result = dict(lag=lag,cost=cost,events=sum(t["n"] for t in aligned),streams=len(names),
                  repos=len(set(names)),failures=sum(t["failures"] for t in aligned),
                  cold=used[0],fresh=used[1],stale=used[2],routed=used[3])
    main,means = {},{}
    for method in METHODS:
        count = np.zeros(4,dtype=np.int64)
        terms,calib,proper = [],[],[]
        for _,_,s,p,_,f in streams:
            v = p[method]
            a = v>cost
            observed = s>=0
            line = wait_terms(f,a,cost)
            count += line[:,:4].sum(axis=0).astype(np.int64)
            terms.append(line.mean(axis=0))
            # Unknown periods default to no advisory. Score calibration only where eligible.
            if observed.any():
                calib.append(band(v[observed],f[observed]))
                proper.append(np.mean((v[observed]-f[observed])**2))
            else:
                calib.append(None)
                proper.append(None)
        scores = by_repo(terms,names)
        means[method] = scores[:,-1]
        row = describe_wait(scores.mean(axis=0),cost)
        row["counts"] = count.tolist()
        if full:
            valid = [i for i,r in enumerate(calib) if r is not None]
            active = [names[i] for i in valid]
            row.update(calibration=describe_bins(by_repo([calib[i] for i in valid],active).mean(axis=0)),
                       brier=float(by_repo([proper[i] for i in valid],active).mean()),valid_streams=len(active))
        main[method] = row
    result["methods"] = main
    bounds = {}
    for other in (*RIVALS,"projected","never"):
        terms = [effects(f,p["gated"]>cost,p[other]>cost,cost).mean(axis=0)
                 for _,_,_,p,_,f in streams]
        bounds[other] = describe_effect(by_repo(terms,names).mean(axis=0))
    result["relative_pause"] = bounds
    if full:
        result["workflows"] = aligned
        result["repo_loss"] = {name:{method:float(values[i]) for method,values in means.items()}
                               for i,name in enumerate(sorted(set(names)))}
        draws = np.random.default_rng(SEED).integers(0,result["repos"],size=(REPS,result["repos"]))
        result["contrasts"] = {k:confidence(means["gated"]-means[k],draws) for k in RIVALS}
        result["trace"] = [dict(repo=obj["repo"],workflow=obj["workflow"],source=s.tolist(),
                                branch="".join(map(str,branch.astype(int))),
                                warnings={m:"".join(map(str,(p[m]>cost).astype(int))) for m in METHODS})
                           for _,obj,s,p,branch,_ in streams]
    return result


def run(bound,out):
    check(freeze()==LOCK.read_bytes(),"unfrozen")
    parts = load(bound)
    out.mkdir(parents=True,exist_ok=False)
    rows = np.vstack([part[-1] for part in parts]).astype("<f4")
    raw = save(out/"advisory.f32",rows.tobytes())
    primary = evaluate(parts,*PRIMARY,full=True)
    trace = save(out/"decisions.json",encode(primary.pop("trace")))
    check(LOCK.read_bytes()==freeze(),"drift")
    sensitivity = [evaluate(parts,d,c) for d in LAGS for c in COSTS if (d,c)!=PRIMARY]
    by_panel = {key:evaluate([part for part in parts if part[0]==key],*PRIMARY) for key in PANELS}
    detail = save(out/"sensitivity.json",encode(dict(panels=by_panel,grid=sensitivity)))
    for v in primary["contrasts"].values():
        v["supported"] = bool(v["worst_omit"]<0 and v["family_mean95"][1]<0 and v["bootstrap95"][1]<0)
    result = dict(protocol=digest(freeze()),primary=primary,weights=raw,decisions=trace,sensitivity=detail,
                  retrospective_support=all(v["supported"] for v in primary["contrasts"].values()))
    check(LOCK.read_bytes()==freeze(),"drift")
    save(out/"summary.json",encode(result))
    print(primary["contrasts"],result["retrospective_support"])


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("--freeze",action="store_true")
    p.add_argument("--bound",type=Path)
    p.add_argument("--out",type=Path)
    args = p.parse_args()
    if args.freeze:
        check(args.out is None and args.bound is None,"freeze")
        print(save(LOCK,freeze()))
    else:
        check(args.out is not None and args.bound is not None,"paths")
        run(args.bound,args.out)
