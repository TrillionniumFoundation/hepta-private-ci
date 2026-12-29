"""Check incremental accumulation and two alternatives on the same image order."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import torch

from image_trial import setup,ORDERS,REPLAY,draws,digest,require,arrayid,save,HERE
from image_pairs import summary
from temporal_state import extract,mse
from shared_row import dictionaries,context,fit,code,decode,compile_row,online

PLAN = "4c92d7dcd403d7b5e2fc675eea3d355ec3000c80"
RANK = "3f016f24caf9e37a657e05c2af0dda40ac4f753de685a1a8e5b28889cca23979"
PAIR = "3220fcb6bd59dd33c499064f8075028b46aa5a89a53b31dc30bf2c5920a851fd"


def one(s,train,types,data,prior,base,folder,lowrank,out):
    torch.manual_seed(s)
    net = train.make_model("hcsn_state",types)
    net.eval()
    net.requires_grad_(False)
    t = clock()
    i,stream = draws(s)
    require(prior["seed"]==base["seed"]==s and prior["index"]==base["training_index"]==stream,
            "matched")
    idx = i.flatten()
    u,inv = idx.unique(return_inverse=True)
    require(torch.equal(u[inv],idx),"indices")
    pixels = data["train"][0]
    seen = pixels[idx]
    valid = data["validation"][0]
    unique,_ = extract(net,pixels[u])
    z = unique[inv]
    val,_ = extract(net,valid)
    prepare_ns = clock()-t
    d,dict_ns = dictionaries(seen)
    models,rows = {},{}
    for arm in ("one","two"):
        models[arm],rows[arm] = fit(arm,z,seen,val,valid,d)
    del z,unique,val
    test = data["test"][0]
    t = clock()
    q,_ = extract(net,test)
    observe_ns = clock()-t
    residuals = {}
    for k,m in models.items():
        t = clock()
        artifact = compile_row(m)
        setup_ns = clock()-t
        t = clock()
        c = online(artifact,q,k)
        pred = decode(m,c)
        run_ns = clock()-t
        t = clock()
        direct = code(m,context(q,k))
        other = decode(m,direct)
        gold_ns = clock()-t
        err = [float((c-direct).abs().max()),float((pred-other).abs().max())]
        require(max(err)<1.e-9,"code")
        residuals[k] = (pred-test.double()).square().mean((1,2))
        rows[k].update(mse(pred,test),setup_ns=setup_ns,online_ns=run_ns,direct_ns=gold_ns,
          whole_ns=prepare_ns+dict_ns+rows[k]["fit_ns"]+setup_ns,errors=err,
          weights=[arrayid(v) for v in m],output=arrayid(pred),residuals=arrayid(residuals[k]))
        if k=="two":
            for mode in ("zero","swap"):
                rows[k][mode] = mse(decode(m,code(m,context(q,mode))),test)
    torch.save(residuals,out/("shared_"+str(s)+".pt"))
    old = torch.load(lowrank/("rank_"+str(s)+".pt"),weights_only=True,map_location="cpu")["all"]
    g = torch.load(folder/("img"+str(s))/"G/residuals.pt",weights_only=True,map_location="cpu")
    require(arrayid(old)==prior["arms"]["all"]["errors"] and
            arrayid(g)==next(v["errors"] for v in base["rows"] if v["key"]=="G"),"errors")
    delta = {k:v-residuals["two"] for k,v in
             (("rank",old.mean(1)),("pca",g),("current",residuals["one"]))}
    earlier_ns = prior["index_ns"]+prior["extract_ns"]+prior["arms"]["all"]["fit_ns"]
    print(s,rows["two"]["mse"],rows["two"]["whole_ns"],flush=True)
    return dict(seed=s,stream=stream,prepare_ns=prepare_ns,basis_ns=dict_ns,
                observe_ns=observe_ns,arms=rows,earlier_ns=earlier_ns,
                paired={k:summary(v.numpy()) for k,v in delta.items()}),delta


def run(src,subset,replay,folder,pairs,lowrank,out):
    train,types,data = setup(src,subset,replay)
    history = lowrank/"rank.json"
    require(digest(history)==RANK and digest(pairs)==PAIR,"inputs")
    files = json.loads(pairs.read_bytes())["files"]
    prev = json.loads(history.read_bytes())
    out.mkdir(mode=0o700)
    rows,groups = [],[]
    for s,r in zip(ORDERS,prev["rows"],strict=True):
        f = folder/("image_"+str(s)+".json")
        require(digest(f)==files[f.name],"image")
        row,diff = one(s,train,types,data,r,json.loads(f.read_bytes()),folder,lowrank,out)
        rows.append(row)
        if s!=2953:
            groups.append(diff)
    paired = {k:summary(torch.stack([v[k] for v in groups]).mean(0).numpy()) for k in groups[0]}
    save(out/"shared.json",dict(plan=PLAN,previous=RANK,pairs=PAIR,replay=REPLAY,
        rows=rows,paired=paired,sources={k:digest(HERE/k) for k in ("image_trial.py",
        "image_readout.py","image_pairs.py","temporal_state.py","shared_row.py","shared_trial.py")},
        production=False,settlement=False))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
