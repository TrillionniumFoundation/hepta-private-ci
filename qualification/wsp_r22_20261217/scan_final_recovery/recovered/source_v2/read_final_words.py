"""WeightCode SCAN F on frozen C choices only. Uses no optimizer or GPU.

The CLI requires the SHA-256 receipt independently obtained from inspect_arms.py
--freeze together with a directory of 0.npz through 7.npz and the reproduction's
public weight directory. This explicit v2 replaces only child materialization
with the retained 257 final F32 words. It does not recover the missing delta NPZ.
F content, metric code, model order, selection and gates below remain unchanged.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

os.environ.update(OPENBLAS_NUM_THREADS="2", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
if not __debug__:
    raise RuntimeError("Checks require normal Python assertion semantics")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(path, frozen_sha):
    assert sha(path) == frozen_sha
    data = json.loads(path.read_bytes())
    assert data["schema"] == "wsp.scan.selection.v1" and data["frozen"] is True
    assert data["F_evaluated"] is False and data["candidates"] == 64
    assert data["source_commit"] == "297c24db4b63c09a78d3552ac5f90865eaf95c9a"
    assert set(map(int, data["sources"])) == set(range(8))
    assert data["fixed_lr"] == .001 and data["fixed_steps"] == 300
    datasets = ["experience65", "rules1024_plus_experience65"]
    scopes = ["full", "program_mask_257"]
    assert set(data["groups"]) == {a + "/" + b for a in datasets for b in scopes}
    for k, group in data["groups"].items():
        assert set(group) == {"fixed", "C"}
        a, b = k.split("/")
        start = datasets.index(a) * 4 + scopes.index(b) * 2
        assert group["fixed"]["key"] == a + ":" + b + ":0.001:300"
        assert group["fixed"]["shard"] == start
        for kind, choice in group.items():
            if choice["key"] == "original":
                assert kind == "C" and choice["params_sha256"] == data["base"]
            else:
                assert choice["shard"] in (start, start+1)
                assert choice["key"].startswith(a+":"+b+":")
                if kind == "C":
                    assert choice["old"] >= 992
    return data


def evaluate(path, frozen_sha, root, artifacts):
    chosen = manifest(path, frozen_sha)
    assert set(artifacts) == set(range(8))
    for i, file in artifacts.items():
        assert sha(file) == chosen["sources"][str(i)]["params_sha256"]
    import numpy as np
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.evalkit import scanskill as K
    from weightcode.examples.scan import test_rows, CHILD_SHA256, INSTANCE_ID, PROGRAM_SHA256, SESSION_ID
    d = root / "downloads"
    assert sha(d / "hf/records/sessions" / SESSION_ID / "final/centroid_meanrow_floor.py") == PROGRAM_SHA256
    for fn, h in S.RAW_SHA256.items():
        assert sha(d / "scan" / fn) == h
    inst = load_instance(d / "hf/weights/instances" / INSTANCE_ID)
    base = inst.params
    assert params_sha256(base) == chosen["base"]
    from child_words import materialize
    direct, _materialization = materialize(
        base, chosen["base"], chosen["direct"], root / "PUBLIC_CHILD_ORIGINAL.json")
    assert params_sha256(direct) == chosen["direct"] == CHILD_SHA256
    models = {chosen["base"]:base, chosen["direct"]:direct}
    labels = {"original":chosen["base"], "direct":chosen["direct"]}
    for group, parts in chosen["groups"].items():
        for role, row in parts.items():
            h = row["params_sha256"]
            labels[group+"/"+role] = h
            if h in models:
                continue
            with np.load(artifacts[row["shard"]], allow_pickle=False) as store:
                params = {k:store[row["prefix"]+k] for k in base}
            assert params_sha256(params) == h
            assert all(np.isfinite(v).all() and v.shape == base[k].shape for k,v in params.items())
            models[h] = params
    # No F examples or predictions before manifest and all model identities pass.
    new, old = test_rows(d / "scan", inst.private)
    partitions = {"new":new, "old":old}
    f = {"selection_sha256":frozen_sha, "labels":labels, "unique_models":len(models),
         "batch":64, "results":{}, "F_evaluated":True}
    correct = {}
    for h, params in models.items():
        pred = {side:K.predict(inst.forward, params, part["x"], 64) for side,part in partitions.items()}
        if h == chosen["base"]:
            baseline = pred
        metrics = {s:K.part_summary(partitions[s]["y"],baseline[s],p) for s,p in pred.items()}
        f["results"][h] = {"metrics":metrics, "prediction_sha256":{
            s:hashlib.sha256(np.ascontiguousarray(p,dtype="<i8").tobytes()).hexdigest() for s,p in pred.items()}}
        correct[h] = {}
        for s,p in pred.items():
            target = partitions[s]["y"]
            acc = K.rows_right(target, p)
            assert int(acc.sum()) == round(metrics[s]["em_child"] * metrics[s]["n"])
            correct[h][s] = acc
    for h in models:
        for s, a in correct[chosen["direct"]].items():
            b = correct[h][s]
            f["results"][h]["metrics"][s]["paired_vs_direct"] = {
                "both":int((a & b).sum()), "direct_only":int((a & ~b).sum()),
                "other_only":int((~a & b).sum()), "neither":int((~a & ~b).sum())}
    assert params_sha256(base) == chosen["base"]
    return f


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("manifest", type=Path)
    args.add_argument("frozen_sha")
    args.add_argument("root", type=Path)
    args.add_argument("artifacts", type=Path)
    a = args.parse_args()
    result = evaluate(a.manifest, a.frozen_sha, a.root, {i:a.artifacts / f"{i}.npz" for i in range(8)})
    print(json.dumps(result, sort_keys=True, allow_nan=False))
