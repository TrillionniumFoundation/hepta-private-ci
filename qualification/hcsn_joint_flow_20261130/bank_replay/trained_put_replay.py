"""Paired train-only CPU replay of three immutable HCSN Flickr checkpoints."""
import ast
import copy
import hashlib
import inspect
import json
import os
import sys
from pathlib import Path

os.umask(0o077)
os.nice(15)
os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"
os.environ["ROCR_VISIBLE_DEVICES"] = ""
os.environ["HIP_VISIBLE_DEVICES"] = ""
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
import torch

ROOT = Path.home() / ".local/state/hcsn-38f92-long-gpu"
DRIVER = ROOT / "driver"
PREFIX = Path.home() / ".local/state/hcsn-3be0-trained-put-projection-v1"
SEEDS = [1543, 1559, 1571]
CHECKPOINTS = [
    "7c642145eaf8b27592ea3d25ec3a7640434c0462ae3640c39470d3ac88c39107",
    "328df15a71d974f0b4575657a979ec8f77c811bf1c9a7f9de0a918ff2c237c69",
    "333c93f9e6e4fdd62af8841f439fed9a1536bc59d2a1ecd1e24ba5a098ab48f9",
]
MODALITIES = ["image", "speech", "text"]
METRICS = ["wall_mark", "fire_mass", "refractory_mass", "live_distribution_l1"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def public_write(path, payload):
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False))
    temp.replace(path)


def cpu_panel():
    assert sha(DRIVER / "panel.py") == "96d340a96aa7d0597490cf38f17d4bd16b8831837fbe745c6058b1e03264d169"
    assert sha(DRIVER / "strict_bank.json") == "15fba20fb53751a5b86116f8118cd8036b05d656ae8ef89783c7e30892186533"
    sys.path.insert(0, str(DRIVER))
    import panel
    # Use the original hash-checked fit=True decoder, training partition and
    # normalization. Only the tensor device and final device barrier change.
    src = inspect.getsource(panel.module_and_panel)
    assert src.count("k.dev='cuda'") == 1 and src.count("torch.cuda.synchronize()") == 1
    src = src.replace("k.dev='cuda'", "k.dev='cpu'").replace("torch.cuda.synchronize()", "pass")
    scope = dict(panel.__dict__)
    exec(compile(src, "<verified-cpu-panel>", "exec"), scope)
    kernel, metadata = scope["module_and_panel"](panel.START_PATH, DRIVER / "strict_bank.json", True)
    assert all(a.device.type == "cpu" for a in kernel.B)
    original = json.loads((ROOT / "out/NORMALIZATION.json").read_text())
    comparison = {key: [a == b for a, b in zip(metadata[key], original[key], strict=True)] for key in original}
    return kernel, {"normalization_equals_original_hash_by_modality": comparison,
                    "original": original, "cpu": {key: metadata[key] for key in original},
                    "panel_sha256": metadata["verified_panel"], "original_archived_source_sha256": metadata["verified_source"]}


def trace_wrapper(kernel):
    # Observe the exact source's state immediately after every population step.
    import panel
    raw = panel.START_PATH.read_text()
    tree = ast.parse(raw)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Mix")
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "series")
    code = ast.get_source_segment(raw, method)
    assert code.count("vals.append(last)") == 1
    code = code.replace("vals.append(last)", "self._trace.append((last.clone(), fire.clone(), refractory.clone(), live.clone()))\n            vals.append(last)")
    scope = dict(kernel.__dict__)
    exec(compile(code, "<observed-series>", "exec"), scope)
    return scope["series"]


def rank_report(left, right, altered_left, altered_right):
    exact = (left @ right.T).numpy()
    approx = (altered_left @ altered_right.T).numpy()
    n = len(exact)
    a = np.argsort(-exact, axis=1, kind="stable")
    b = np.argsort(-approx, axis=1, kind="stable")
    def positive_rank(order):
        return np.argmax(order == np.arange(n)[:, None], axis=1) + 1
    ar, br = positive_rank(a), positive_rank(b)
    return {
        "queries": n, "exact_r1": float(np.mean(ar == 1)), "approx_r1": float(np.mean(br == 1)),
        "exact_r5": float(np.mean(ar <= 5)), "approx_r5": float(np.mean(br <= 5)),
        "exact_mrr": float(np.mean(1/ar)), "approx_mrr": float(np.mean(1/br)),
        "top1_identity_changed": int(np.sum(a[:,0] != b[:,0])),
        "full_order_changed": int(np.any(a != b, axis=1).sum()),
        "true_rank_changed": int((ar != br).sum()),
        "true_rank_max_displacement": int(np.abs(ar-br).max()),
        "max_abs_retrieval_logit_change": float(np.abs(exact-approx).max()),
    }


def evaluate(seed, expected, kernel, fn, ids):
    folder = ROOT / "out" / f"{seed}-full"
    path = folder / "s960.pt"
    receipt = json.loads((folder / "progress.json").read_text())["points"]["s960"]["sha256"]
    assert sha(path) == expected == receipt
    model = kernel.ScaleNet("full").eval()
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    changed = copy.deepcopy(model)
    assert all(torch.equal(a,b) for a,b in zip(model.parameters(),changed.parameters(),strict=True))
    original_put = model.cells[0].loss.clone()
    x = np.asarray(kernel.bank[0]); equity = np.asarray(kernel.bank[1]); put = np.asarray(kernel.bank[2])
    projected = np.clip(1.9211663675261053 - 1.776533534276009*x + .22671631781056636*equity, min(put), max(put))
    assert np.max(np.abs(put-projected)) < .004733259
    for cell in changed.cells:
        assert torch.equal(cell.loss, torch.as_tensor(put, dtype=torch.float32))
        cell.loss.copy_(torch.tensor(projected, dtype=cell.loss.dtype))
    assert torch.equal(model.cells[0].loss, original_put)
    base_outputs, alt_outputs, moments, errors = [], [], {}, {}
    # columns are (absolute sum, max, count); sums/counts refer to valid tokens
    # only. live_distribution_l1 sums nodewise absolute mass errors per channel.
    for j, selected in enumerate(ids):
        zs, za = [], []
        for chunk in np.array_split(selected, len(selected)//4):
            mask = kernel.M[j][chunk] if kernel.M[j] is not None else None
            traces = []
            for network, outputs in ((model,zs),(changed,za)):
                for cell in network.cells:
                    cell._trace = []
                    cell.series = fn.__get__(cell, type(cell))
                outputs.append(network(j, chunk))
                traces.append([cell._trace for cell in network.cells])
            for layer,(exact,approx) in enumerate(zip(*traces,strict=True)):
                for t,(a,b) in enumerate(zip(exact,approx,strict=True)):
                    valid = mask[:,t] if mask is not None else slice(None)
                    dest = moments.setdefault(f"{j}/{layer}/{t}", np.zeros((4,3)))
                    for m,(u,v) in enumerate(zip(a,b,strict=True)):
                        d=(u[valid]-v[valid]).abs()
                        if m==3:d=d.sum(-1)
                        if d.numel():
                            dest[m,0]+=d.double().sum().item()
                            dest[m,1]=max(dest[m,1],d.max().item())
                            dest[m,2]+=d.numel()
        z,a=torch.cat(zs),torch.cat(za)
        # Check observation instrumentation itself on a fresh native exact pass.
        from types import MethodType
        for cell in model.cells:
            cell.series=MethodType(kernel.Mix.series,cell)
        assert torch.equal(model(j, selected[:4]), z[:4])
        errors[MODALITIES[j]]={"embedding_component_max_abs":(z-a).abs().max().item(),
                               "embedding_l2_mean":(z-a).norm(dim=-1).mean().item(),
                               "embedding_l2_max":(z-a).norm(dim=-1).max().item()}
        base_outputs.append(z);alt_outputs.append(a)
    rank = {}
    for i in range(3):
        for j in range(3):
            if i!=j:rank[MODALITIES[i]+"_to_"+MODALITIES[j]]=rank_report(base_outputs[i],base_outputs[j],alt_outputs[i],alt_outputs[j])
    return {"seed":seed,"checkpoint_sha256":expected,"trajectory_columns":["mae","max_abs","count"],
            "trajectory_metrics":METRICS,"trajectory_keys":"modality/layer/step, all zero-based",
            "trajectory":{k:[[a/max(c,1.),b,int(c)] for a,b,c in block] for k,block in moments.items()},
            "embeddings":errors,"retrieval":rank,"native_forward_replay_verified":True}


def main():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    kernel,metadata=cpu_panel()
    fn=trace_wrapper(kernel)
    rng=np.random.default_rng(113002911)
    photos=rng.choice(6000,48,replace=False)
    clips=5*photos+rng.integers(0,5,len(photos))
    ids=[photos,clips,clips]
    out={"schema":"hepta-trained-flickr-put-projection-v1","torch":str(torch.__version__),"device":"cpu",
         "sample":"48 authentic training photo identities plus one matching speech/text caption per photo; six paired 48-way retrieval directions.",
         "sample_sha256":hashlib.sha256(np.stack(ids).astype("<i8").tobytes()).hexdigest(),
         "source_sha256":sha(Path(__file__)),"analytic_bank_sha256":sha(DRIVER/"strict_bank.json"),
         "preprocessing":metadata,"trained_checkpoints":[]}
    with torch.inference_mode():
        for seed,expected in zip(SEEDS,CHECKPOINTS,strict=True):
            row=evaluate(seed,expected,kernel,fn,ids)
            out["trained_checkpoints"].append(row)
            public_write(PREFIX.with_suffix(".json"),out)
            print(json.dumps({"seed":seed,"directional_top1_changes":[m["top1_identity_changed"] for m in row["retrieval"].values()],"normalization_equal":metadata["normalization_equals_original_hash_by_modality"]}),flush=True)
    print("complete",len(out["trained_checkpoints"]),sha(PREFIX.with_suffix(".json")),flush=True)


if __name__=="__main__":
    main()
