"""Fit the same scalar by sequence intervals, Adam and convex token CE."""
import json
from pathlib import Path
import sys
import bias_intervals as I
import numpy as np


def train(zs, parts, initial):
    # The logit of J is intercept+b. Other actions are constant. Work in
    # float64 for the optimizer, and write the resulting scalar as float32.
    z = np.concatenate(zs).astype(np.float64)
    y = np.concatenate([p["y"] for p in parts])
    z = z[y != -1]
    y = y[y != -1]
    t = z[:, I.J] - np.logaddexp.reduce(np.delete(z, I.J, axis=1), axis=1)
    p = (y == I.J).mean()
    def derivative(b):
        return (1/(1+np.exp(-(t+b)))).mean() - p
    def ce(b):
        return float((np.logaddexp.reduce(z + np.eye(7)[I.J]*b, axis=1)
                      - z[np.arange(len(y)),y] - (y==I.J)*b).mean())
    params = dict()
    for lr in (.0001,.001,.01,.1):
        b = float(initial)
        m = v = 0.
        for step in range(1,301):
            g = derivative(b)
            m = .9*m + .1*g
            v = .999*v + .001*g*g
            b -= lr*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
        params[f"adam_{lr}"] = float(np.float32(b))
    a,b = -32.,32.
    assert derivative(a) < 0 < derivative(b)
    for _ in range(64):
        mid = (a+b)/2
        if derivative(mid) < 0:
            a = mid
        else:
            b = mid
    params["ce_min"] = float(np.float32((a+b)/2))
    pair = [I.intervals(z,p["y"]) for z,p in zip(zs,parts)]
    params["midpoint"] = I.choose(pair,True)["bias"]
    stats = {k:dict(bias=b, train_correct=sum(I.score(x,b) for x in pair), train_ce=ce(b),
                    derivative=float(derivative(b))) for k,b in params.items()}
    assert abs(stats["ce_min"]["derivative"]) < 1e-7
    assert min(v["train_ce"] for v in stats.values()) >= stats["ce_min"]["train_ce"] - 1e-12
    return stats


def blockers(z, y):
    lo,hi = I.intervals(z,y)
    z = z.copy()
    z[...,I.J] = -np.inf
    rival = z.argmax(-1)
    impossible = np.any((y != -1) & (y != I.J) & (y != rival),axis=1)
    assert np.all((lo >= hi)[impossible])
    return dict(irreparable_rival=int(impossible.sum()),
                empty_interval_other=int(((lo >= hi) & ~impossible).sum()),
                individually_reachable=int((lo < hi).sum()))


def main(d,patch):
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.harness.seqskill import scan_experience
    from weightcode.evalkit import scanskill as K
    inst = load_instance(d / "hf/weights/instances/ncc5c260f")
    base=inst.params
    child={k:v.copy() for k,v in base.items()}
    for k,m in patch["patch"].items():
        child[k].reshape(-1)[m["indices"]] = np.array(m["child_f32_bits"],dtype=np.uint32).view(np.float32)
    assert params_sha256(base) == patch["base_sha256"] and params_sha256(child) == patch["child_sha256"]
    exp,meta = scan_experience(inst)
    assert meta["content_sha256"] == "9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255"
    fit = [dict(x=exp["x_"+k], y=exp["y_"+k]) for k in ("prim","old")]
    results = dict(F_evaluated=False, opt_steps=300, train_rows=65, arms={})
    models = {}
    for bits in ("00","01","10","11"):
        m = {**base, "head.bias":base["head.bias"].copy()}
        m["head.bias"][I.J] = 0
        for bit,k in zip(bits,("tok_emb.weight","head.weight")):
            if bit == "1":
                m[k] = child[k]
        zs = [I.logits(inst,m,p) for p in fit]
        models[bits] = m
        results["arms"][bits] = dict(candidates=train(zs,fit,base["head.bias"][I.J]))
    print("training_done",flush=True)
    spl = S.build_condition_splits(d / "scan","addprim_jump").private
    data = [spl["V_select"],spl["old_select"]]
    for bits,m in models.items():
        arm = results["arms"][bits]
        zs = [I.logits(inst,m,p) for p in data]
        allowed = [I.intervals(z,p["y"]) for z,p in zip(zs,data)]
        arm["new_limit"] = blockers(zs[0],data[0]["y"])
        for k,r in arm["candidates"].items():
            b = r["bias"]
            r["new"],r["old"] = [I.score(x,b) for x in allowed]
            for i,p in enumerate(data):
                pred = I.predict(zs[i],b)[0]
                assert K.rows_right(p["y"],pred).sum() == r[("new","old")[i]]
            if bits == "11" and k in ("ce_min","adam_0.001"):
                model = {**m,"head.bias":m["head.bias"].copy()}
                model["head.bias"][I.J] = b
                for i,p in enumerate(data):
                    assert np.array_equal(K.predict(inst.forward,model,p["x"],64),I.predict(zs[i],b)[0])
                r["full_forward_rechecked"] = True
        print(bits,arm["new_limit"],flush=True)
    assert params_sha256(base) == patch["base_sha256"]
    return results


if __name__ == "__main__":
    result=main(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_bytes()))
    print("complete",json.dumps(result,separators=(",",":"),allow_nan=False))
