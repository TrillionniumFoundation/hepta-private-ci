"""Reconstruct an original 15-step Adam sequence and reprice its fixed gradients without clipping."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import numpy as np
import torch


def packed(path, index, root):
    data = path.read_bytes()
    row = index[path.relative_to(root).as_posix()]
    if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError(str(path))
    return torch.load(io.BytesIO(data), map_location="cpu", weights_only=True)


def frozen_arrays(x, names):
    return {n:x[n].detach().numpy().copy() for n in names}


def step(state, grads, group):
    a, b = group["betas"]
    energy = 0.
    updates = {}
    for n, g in grads.items():
        if g is None:
            continue
        grad = g.detach().numpy()
        m, v, w, count = state[n]
        m *= a
        m += (1-a)*grad
        v *= b
        v += (1-b)*grad**2
        count += 1
        change = -(group["lr"]/(1-a**count))*m/(np.sqrt(v)/np.sqrt(1-b**count)+group["eps"])
        w += change
        updates[n] = change
        energy += float(np.vdot(change,change))
        state[n] = (m,v,w,count)
    return np.sqrt(energy), updates


def compare(a,b):
    aa, bb, dot, diff = [0.]*4
    for k in a:
        x, y = a[k], b[k]
        aa += np.vdot(x,x); bb += np.vdot(y,y)
        dot += np.vdot(x,y); diff += np.vdot(x-y,x-y)
    return {"l2_recorded_clip_path":float(np.sqrt(aa)), "l2_fixed_raw_gradient_path":float(np.sqrt(bb)),
            "clip_to_raw_displacement_ratio":float(np.sqrt(aa/bb)), "cosine":float(dot/np.sqrt(aa*bb)),
            "l2_difference":float(np.sqrt(diff))}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("producer_directory",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    root=args.producer_directory
    index_file=root/"ALL_FILES.json"
    ix=json.loads(index_file.read_bytes())["files"]
    t=root/"trajectory"
    init=packed(t/"INITIAL.pt",ix,root)
    group=init["optimizer"]["param_groups"][0]
    assert not init["optimizer"]["state"] and not any(group[k] for k in ("weight_decay","amsgrad","maximize"))
    torch.set_num_threads(1)
    rows=[]
    max_err=0.; state_err=0.
    for idx, folder in enumerate(sorted(t.glob("update-*"))):
        raw=packed(folder/"task/GRADIENT-selected.pt",ix,root)
        clip=packed(folder/"CLIPPED_GRADIENT.pt",ix,root)
        post=packed(folder/"POST_UPDATE.pt",ix,root)
        names=raw["parameter_order"]
        if idx==0:
            src=frozen_arrays(init["model"],names)
            def fresh():
                return {n:(np.zeros_like(v),np.zeros_like(v),v.copy(),0) for n,v in src.items()}
            actual, alternate=fresh(),fresh()
        assert len(names)==55 and set(clip)==set(names)==set(raw["parameters"])
        assert all((clip[n] is None)==(raw["parameters"][n] is None) for n in names)
        _, da=step(actual,clip,group);_, db=step(alternate,raw["parameters"],group)
        norm=lambda vec:float(np.sqrt(sum(np.vdot(g.numpy(),g.numpy()) for g in vec.values() if g is not None)))
        rg,cg=norm(raw["parameters"]),norm(clip)
        max_step=0.
        for j,n in enumerate(names):
            m,v,w,count=actual[n]
            max_step=max(max_step,float(np.max(abs(w-post["parameters"][n].numpy()))))
            opt=post["optimizer"]["state"].get(group["params"][j])
            if opt is None:
                assert count==0
            else:
                assert count==opt["step"].item()
                state_err=max(state_err,float(np.max(abs(m-opt["exp_avg"].numpy()))),float(np.max(abs(v-opt["exp_avg_sq"].numpy()))))
        max_err=max(max_err,max_step)
        rows.append({"update":idx,"raw_gradient_norm":rg,"clipped_gradient_norm":cg,
                     "gradient_norm_ratio":cg/rg,"actual_weight_replay_max_error":max_step,**compare(da,db)})
    assert len(rows)==15 and max_err<1e-11 and state_err<1e-10
    final=packed(t/"FINAL.pt",ix,root)
    end_err=max(float(np.max(abs(actual[n][2]-final["model"][n].numpy()))) for n in names)
    assert end_err<1e-11
    endpoint=compare({n:actual[n][2]-src[n] for n in names},{n:alternate[n][2]-src[n] for n in names})
    result={"formal_node":4, "ancestor":"hepta-17-32","objective":"joint target-text Rao-Blackwellized",
            "original_training_seed":202612081801,"original_updates_reviewed":15,"registered_blocks":55,
            "index_sha256":hashlib.sha256(index_file.read_bytes()).hexdigest(),"optimizer":{k:group[k] for k in ("lr","betas","eps")},
            "largest_original_post_weight_error":max_err,"largest_original_moment_error":state_err,
            "final_original_weight_error":end_err,"rows":rows,"endpoint_displacement":endpoint,
            "scientific_scope":"Identical original raw gradient sequence supplied to both Adam arithmetic paths. The alternative generates no fresh state, gradient, schedule or external evaluation."}
    with args.output.open("x") as out:
        json.dump(result,out,sort_keys=True,indent=2)
        out.write("\n")
    print(rows[0],endpoint,max_err,flush=True)


if __name__=="__main__":
    main()
