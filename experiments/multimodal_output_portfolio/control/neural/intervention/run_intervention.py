#!/usr/bin/env python3
"""Held-weight cross-modal reading intervention; no fitting or policy selection."""
import argparse, hashlib, importlib.util, itertools, json, os, time, traceback
from pathlib import Path
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import numpy as np
import torch
BASE_SHA = "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
RESIDUAL_SHA = "ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e"
MANIFESTS = ("520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d", "9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a")
CONTEXTS = ("initial_only", "latest")
PATHS = [()] + [(i,) for i in range(4)] + list(itertools.product(range(4), repeat=2))

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path, value): Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")
def module(path, expected, name):
    if sha(path) != expected: raise ValueError("frozen source hash mismatch: "+name)
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec); spec.loader.exec_module(loaded)
    return loaded
def bindings(root, expected):
    manifest = root/"artifact-manifest.json"
    if sha(manifest) != expected: raise ValueError("manifest hash mismatch")
    return {r["path"]: r for r in json.loads(manifest.read_text())["files"]}
def checkpoint(root, name, table, device):
    path = root/name
    if path.stat().st_size != table[name]["bytes"] or sha(path) != table[name]["sha256"]:
        raise ValueError("checkpoint identity mismatch: "+name)
    return torch.load(path, map_location=device, weights_only=True)

def dictionary(device):
    factors = np.array(list(itertools.product(range(4), repeat=3)))
    a,b,c = factors.T; amp,phase = .4+.15*c,b/4
    tokens = np.stack([a,b,c,(a+b+c)%8],1)
    text = np.eye(8,dtype="float32")[tokens].reshape(64,32)
    t = np.arange(32)/32
    audio = amp[:,None]*np.sin(2*np.pi*((a[:,None]+1)*t+phase[:,None]))
    y,x = np.mgrid[-1:1:6j,-1:1:6j]; cx,cy=(a-1.5)/2,(b-1.5)/2
    image=amp[:,None,None]*np.exp(-((x-cx[:,None,None])**2+(y-cy[:,None,None])**2)/.25)
    video=np.stack([amp[:,None,None]*np.exp(-((x-cx[:,None,None]-.15*k*(c[:,None,None]-1.5))**2+(y-cy[:,None,None])**2)/.25) for k in range(3)],1)
    values=[text,audio,image.reshape(64,-1),video.reshape(64,-1)]
    return torch.tensor(tokens,device=device),[torch.tensor(v,dtype=torch.float32,device=device) for v in values]

def decode(predictions,tokens,templates):
    lp=predictions[0].reshape(-1,4,8).log_softmax(-1)
    scores=-torch.stack([lp[:,j,tokens[:,j]] for j in range(4)]).mean(0)
    decoded=[scores.argmin(1)]
    for m in range(1,4):
        distance=(predictions[m][:,None]-templates[m][None]).square().mean(-1)
        decoded.append(distance.argmin(1))
    return torch.stack(decoded,1).cpu().numpy().astype(np.uint8)

def main(args):
    out=Path(args.output).resolve()
    roots=[Path(args.base_results).resolve(),Path(args.residual_results).resolve()]
    if any(out==r or out.is_relative_to(r) or r.is_relative_to(out) for r in roots):
        raise ValueError("output must not overlap frozen inputs")
    if out.exists() and any(out.iterdir()): raise ValueError("output must be empty or absent")
    out.mkdir(parents=True,exist_ok=True); started=time.perf_counter()
    result=dict(protocol="cross-modal-intervention-v1",complete=False,runs=[],
        source_sha256=sha(__file__),protocol_sha256=sha(args.protocol),paths=PATHS,contexts=CONTEXTS,
        data={"iid":[910611,512],"ood":[910612,512]},
        scope="Exploratory held-weight forced-path diagnostic; no training or policy selection.")
    arrays={}
    try:
        base=module(args.base_source,BASE_SHA,"frozen_original_intervention")
        residual=module(args.residual_source,RESIDUAL_SHA,"frozen_residual_intervention")
        tables=[bindings(r,h) for r,h in zip(roots,MANIFESTS)]
        if not torch.cuda.is_available(): raise RuntimeError("real CUDA required")
        device=torch.device("cuda"); torch.set_num_threads(1); torch.use_deterministic_algorithms(True)
        result.update(torch=torch.__version__,device="cuda",device_name=torch.cuda.get_device_name(device))
        tokens,templates=dictionary(device)
        datasets={s:base.dataset(n,seed,s=="ood",device) for s,(seed,n) in result["data"].items()}
        for split,(xs,ys) in datasets.items():
            factors=ys[0].reshape(-1,4,8).argmax(-1)[:,:3]
            ids=factors[:,0]*16+factors[:,1]*4+factors[:,2]
            assert all(torch.equal(y,template[ids]) for y,template in zip(ys,templates))
            arrays[split+"_target_factor"]=ids.cpu().numpy().astype(np.uint8)
            for m in range(4):
                arrays[f"{split}_input_{m}"]=xs[m].cpu().numpy()
                arrays[f"{split}_target_{m}"]=ys[m].cpu().numpy()
        def guard():
            if time.perf_counter()-started>args.max_seconds: raise TimeoutError("bounded source time exceeded")
        class ScopedMeter(base.Meter):
            def __init__(self,subject):
                self.forward=self.training_dense=self.calls=0
                self.handles=[layer.register_forward_hook(self.hook) for layer in subject.modules() if isinstance(layer,torch.nn.Linear)]
        for seed in (11,23,37):
            for mode in ("hepta","ordinary"):
                source=checkpoint(roots[0],f"checkpoint_{seed}_{mode}.pt",tables[0],device)
                assert source["width"]==12 and source["mode"]==mode
                original=base.Generator(12,mode).to(device); original.load_state_dict(source["generator"])
                for training_arm in CONTEXTS:
                    guard()
                    fitted=checkpoint(roots[1],f"residual_{seed}_{mode}_{training_arm}.pt",tables[1],device)
                    assert fitted["arm"]==training_arm and fitted["mode"]==mode and fitted["seed"]==seed
                    model=residual.ResidualGenerator(original,training_arm).to(device)
                    model.drive.load_state_dict(fitted["drive"]); model.delta.load_state_dict(fitted["delta"]); residual.freeze(model)
                    tensor_hash=residual.state_hash(model); meter=ScopedMeter(model)
                    record=dict(seed=seed,mode=mode,training_arm=training_arm,tensor_sha256=tensor_hash,splits={})
                    result["runs"].append(record)
                    for split,(xs,ys) in datasets.items():
                        guard(); stem=f"{seed}_{mode}_{training_arm}_{split}"
                        context_tables,performances=[],[]
                        with torch.no_grad():
                            for context in CONTEXTS:
                                model.arm=context; before=meter.snap(); base.sync(device); tick=time.perf_counter()
                                states=residual.tree(model,xs); base.sync(device)
                                measured=dict(seconds=time.perf_counter()-tick,**base.difference(before,meter.snap()))
                                assert measured["forward_dense_macs"]==len(xs[0])*(residual.INITIAL+5*sum(residual.A))
                                assert list(states)==PATHS
                                context_tables.append(states); performances.append(measured)
                                arrays[f"{stem}_{context}_utility"]=torch.stack([base.utility(states[p][2],ys) for p in PATHS]).cpu().numpy()
                                arrays[f"{stem}_{context}_loss"]=torch.stack([base.losses(states[p][2],ys) for p in PATHS]).cpu().numpy()
                                arrays[f"{stem}_{context}_factor"]=np.stack([decode(states[p][2],tokens,templates) for p in PATHS])
                                for m in range(4):
                                    arrays[f"{stem}_{context}_example0_prediction_{m}"]=torch.stack([states[p][2][m][0] for p in PATHS]).cpu().numpy()
                            old,new=context_tables; differences=[]
                            for p in PATHS:
                                delta=torch.stack([(new[p][2][m]-old[p][2][m]).abs().amax(1) for m in range(4)],1)
                                if len(p)<2 or p[0]==p[1]:
                                    assert not bool(delta.any())
                                    assert all(torch.equal(x,y) for x,y in zip(old[p][0],new[p][0]))
                                    assert all(torch.equal(x,y) for a,b in zip(old[p][1],new[p][1]) for x,y in zip(a,b))
                                else:
                                    assert all(torch.equal(old[p][2][m],new[p][2][m]) for m in range(4) if m!=p[1])
                                differences.append(delta.cpu().numpy())
                            arrays[f"{stem}_output_linf"]=np.stack(differences)
                        record["splits"][split]=dict(execution=performances,invariant_paths=9,mixed_paths=12,
                            actual_nonzero_values=int(np.count_nonzero(arrays[f"{stem}_output_linf"])))
                        del states,context_tables,old,new
                    assert residual.state_hash(model)==tensor_hash
                    record["meter_final"]=meter.snap()
                    for handle in meter.handles: handle.remove()
                    save(out/"result.json",result)
        result["complete"]=True
    except Exception as error:
        result["failure"]=type(error).__name__+": "+str(error); result["traceback"]=traceback.format_exc()
    result["elapsed_seconds"]=time.perf_counter()-started
    np.savez_compressed(out/"request_tables.npz",**arrays)
    result["tables_sha256"]=sha(out/"request_tables.npz"); save(out/"result.json",result)
    save(out/"artifact-manifest.json",dict(schema="hepta-artifact-manifest-v1",request_id=args.request_id,
        files=[dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(out.iterdir()) if p.name!="artifact-manifest.json"]))
    print(json.dumps({k:result.get(k) for k in ("complete","elapsed_seconds","failure")}))
    return 0 if result["complete"] else 4

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("base-source","residual-source","base-results","residual-results","protocol","output","request-id"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--max-seconds",type=float,default=480)
    raise SystemExit(main(parser.parse_args()))
