"""Audit identical seed exposure, per-window comparisons and layer collapse."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import torch
from lm_controls import ARMS, SEEDS, metrics


def read_weight(folder,name):
    p=folder/"weights"/name
    if p.exists():
        return p.read_bytes()
    with zipfile.ZipFile(folder/"weights.zip") as z:
        return z.read(name)


def endpoint(source,ours,prior,testrows,bank,device,original):
    a=json.loads((ours/"result.json").read_text())
    b=json.loads((prior/"result.json").read_text())
    assert a["device"]==b["device"]
    allrows={**b["arms"],**a["arms"]}
    models=("prices","moments","static","attention",*ARMS)
    out={}; curves={}
    for kind in models:
        rows=[allrows[f"{kind}-{s}"] for s in SEEDS]
        # Same index sequence, terminal checkpoint and exposure for every arm.
        for s,r in zip(SEEDS,rows):
            parent=allrows[f"prices-{s}"]
            assert r["train_index_sha256"]==parent["train_index_sha256"]
            assert r["steps"]==384 and r["exposures"]==196608
            assert r["max_reload_difference"]<1e-5
        values=np.array([r["test"]["per_window"] for r in rows])
        assert values.shape==(3,512)
        curves[kind]=values
        rec={"parameters":int(rows[0]["parameters"]),"seed_bpb":[r["test"]["bpb"] for r in rows],
             "mean_bpb":float(values.mean()),"mean_fit_seconds":float(np.mean([r["fit_seconds"] for r in rows])),
             "mean_init_reload_test_seconds":float(np.mean([r["init_seconds"]+r["reload_seconds"]+r["test_seconds"] for r in rows])),
             "mean_validation_bpb":[float(np.mean([r["checks"][i]["validation_bpb"] for r in rows])) for i in range(3)]}
        if kind in ARMS:
            items=[r["validation_diagnostics"]["384"] for r in rows]
            for s,r in zip(SEEDS,rows):
                blob=read_weight(ours,f"{kind}-{s}.pt")
                assert hashlib.sha256(blob).hexdigest()==r["weights_sha256"]
        else:
            items=[]
            for seed,r in zip(SEEDS,rows):
                model=original.build(kind,bank).to(device)
                blob=read_weight(prior,f"{kind}-{seed}.pt")
                assert hashlib.sha256(blob).hexdigest()==r["weights_sha256"]
                model.load_state_dict(torch.load(io.BytesIO(blob),map_location=device,weights_only=True))
                model.eval()
                collect=[[],[]];handles=[]
                for j,layer in enumerate(model.layers):
                    def capture(module,args,value,index=j):
                        collect[index].append(value.detach().cpu())
                    handles.append(layer.register_forward_hook(capture))
                with torch.no_grad():
                    for x in testrows.split(32):
                        model(x[:,:-1])
                for h in handles:h.remove()
                items.append([metrics(torch.cat(c),None) for c in collect])
        layers=[]
        for l in range(2):
            keys=("effective_rank","mean_coordinate_std","near_constant_coordinates","firing_rate",
                  "silent_coordinates","always_on_coordinates","mean_marginal_entropy_bits")
            info={key:[v[l][key] for v in items] for key in keys if key in items[0][l]}
            info["per_seed_all_identical"]=[v[l]["all_token_vectors_identical"] for v in items]
            layers.append(info)
        rec["validation_layers_by_seed"]=layers
        out[kind]=rec
    rng=np.random.default_rng(2751)
    diff={}
    for name,arr in curves.items():
        if name=="prices":continue
        d=arr-curves["prices"]
        # Cluster each source window across the reused training seeds.
        unit=d.mean(0)
        ix=rng.integers(0,len(unit),size=(4096,len(unit)))
        low,high=np.quantile(unit[ix].mean(1),[.025,.975])
        diff[name]={"control_minus_prices_mean_bpb":float(d.mean()),
                    "per_seed_mean":d.mean(1).tolist(),"fixed_seed_window_interval":[float(low),float(high)]}
    return dict(device=a["device"],gpu=a["gpu"],arms=out,paired=diff)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",type=Path,required=True)
    ap.add_argument("--controls-root",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    sys.path.insert(0,str(args.source))
    import model as original
    torch.set_num_threads(1)
    bank=json.loads((args.source/"table.json").read_text())
    val=np.load(args.source/"panels.npz")["validation"].astype(np.int64)
    out={}
    for label,sub in (("cpu","cpu-complete"),("cuda","rocm-complete")):
        dev=torch.device(label)
        out[label]=endpoint(args.source,args.controls_root/("lm_"+label),args.source/sub,torch.as_tensor(val,device=dev),
                            bank,dev,original)
        print(label,[(k,round(x["mean_bpb"],5),round(x["mean_fit_seconds"],3)) for k,x in out[label]["arms"].items()],flush=True)
        for k in ARMS:
            print(label,k,"layer_rank", [q["effective_rank"] for q in out[label]["arms"][k]["validation_layers_by_seed"]],flush=True)
    args.out.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
