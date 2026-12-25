"""Re-create the old readouts on T/early A only and reproduce their historical gates."""
from pathlib import Path
import sys
import os
import time
import json
import hashlib

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

HERE = Path(__file__).resolve().parent
R20 = HERE.parent
PINS = {
    "neuron/joint_credit.py": "18dd524a8f2e96b1bfa331031f008f1b5c70b1f99b835f5605bc02ee3cd6865f",
    "neuron/freeze_next.py": "95be69e1743411af3ad87d1e298517dde869651b0ccce34cb7eb6e20218c566a",
    "neuron/summary.json": "5468c5f91faf7017b0f8567e862e7c25a3056f5f533ebb4c87619e705c4a7e1d",
    "neuron/transfer.json": "dd16c851740721a521a73c939a57e01a7387961bf48e4a748b46073629edbec1",
    "utility/replay.py": "d902f16f6a5a344b9a5e0d8b23875ed06fc227045978f052ec9d55bc0b6f9240",
    "utility/law.py": "5283138630ff8c2b241b6cc87c6950e9bf909888a245ce2a806a699b626cf3c4",
    "chronology/bi5_r13.py": "085282f586baa04e1ef458543904984af3e2726591f012102c81e144ee8cd115",
    "train_transfer/PROTOCOL.md": "9f781f19db00d54d0a8bf12242587f73e3c7fdd5a721d67767927f0b2b3288b0",
}
for path, pin in PINS.items():
    if hashlib.sha256((R20/path).read_bytes()).hexdigest() != pin:
        raise ValueError(path)
sys.path[:0] = [str(R20/k) for k in ("neuron", "utility", "chronology")]
import joint_credit as jc
from joint_credit import check
import freeze_next as fn

ORDER = ("direct","gd","residual_bp")
OLD = {"direct": ("full","flip"), "gd": ("gd","gd_flip"), "residual_bp": ("full","flip"),
       **{f"tanh{s}": (f"mlp_{s}",f"mlp_flip_{s}") for s in (7,23,41)},
       "permuted": ("permuted","permuted_flip")}


def residual_block(x, target):
    """Compute dL/dW from all residuals, without a precomputed X'Y or gradient matrix."""
    n = len(x)
    w = np.zeros((x.shape[1],target.shape[1]))
    lr = 1 / np.linalg.eigvalsh(x.T@x/n+16*np.eye(x.shape[1]))[-1]
    for step in range(1,50001):
        residual = x@w-target
        grad = x.T@residual/n + 16*w
        err = float(abs(grad).max())
        if err < 1e-11:
            return w, dict(steps=step,gradient_inf=err)
        w -= lr*grad
    raise RuntimeError("gradient did not converge")


def train(x, name):
    if name in ("direct","gd","permuted"):
        return jc.fit(x,"drop_price",16,"gd" if name == "gd" else "direct",shuffle=name=="permuted")
    if name == "residual_bp":
        norm = jc.scale(x)
        e,o = jc.design(x,norm,"drop_price")
        m,d = jc.target(jc.outcome(x),jc.GRID)
        even, a = residual_block(e,m)
        odd, b = residual_block(o,d)
        return jc.Model(norm,"drop_price",16,jc.GRID,even,odd), dict(common=a,direction=b)
    return jc.backprop(x,"drop_price",int(name[4:])), None


def measure(x):
    models, diagnostics, timings = {}, {}, {}
    for name in ORDER:
        train(x,name)  # warm-up
    tasks = [name for i in range(12) for name in ORDER[i%3:]+ORDER[:i%3]]
    tasks += ["permuted","tanh7","tanh23","tanh41"]
    for name in tasks:
        wall = time.perf_counter_ns()
        cpu = time.process_time_ns()
        model, info = train(x,name)
        cpu = (time.process_time_ns()-cpu)*1e-6
        wall = (time.perf_counter_ns()-wall)*1e-6
        if name in models:
            check(np.array_equal(model.mean,models[name].mean) and
                  np.array_equal(model.side,models[name].side), "nondeterministic repeats")
        models[name], diagnostics[name] = model, info
        timings.setdefault(name,[]).append((cpu,wall))
    costs = {}
    for name, measurements in timings.items():
        costs[name] = dict(n=len(measurements),
                           cpu_ms_quartiles=np.percentile(measurements,[25,50,75],axis=0)[:,0].tolist(),
                           wall_ms_quartiles=np.percentile(measurements,[25,50,75],axis=0)[:,1].tolist())
    return models, diagnostics, costs


def quality(x, models):
    y = jc.target(jc.outcome(x),jc.GRID)
    ref = models["direct"]
    result = {}
    for name in ORDER:
        m = models[name]
        weight_err, objective, grad_sq, grad_max, exact_excess = 0.,0.,0.,0.,0.
        for X, Y, W, optimum in zip(jc.design(x,m.norm,"drop_price"),y,(m.mean,m.side),(ref.mean,ref.side)):
            residual = X@W-Y
            objective += 0.5*np.sum(residual**2)/len(X) + 8*np.sum(W**2)
            g = X.T@residual/len(X) + 16*W
            d = W-optimum
            weight_err = max(weight_err,float(np.max(abs(d))))
            grad_max = max(grad_max,float(np.max(abs(g))))
            grad_sq += np.sum(g*g)
            exact_excess += .5*np.sum((X@d)**2)/len(X) + 8*np.sum(d*d)
        result[name] = dict(objective=objective, max_weight_error=weight_err,
                            residual_gradient_max=grad_max, residual_gap_proxy=grad_sq/32,
                            curvature_distance_from_direct=exact_excess)
        check(grad_max < 1e-11 and weight_err < 1e-11, "solve accuracy")
    return result


def reproduce(path):
    _, parts, _ = jc.inputs(path)
    x = parts["fit"]
    prior = json.loads((R20/"neuron/summary.json").read_text())
    check(prior["selected"][1:] == ["drop_price",16] and len(x.idx)==874, "feature or fit")
    check(x.time.max()+311000 < parts["B"].time.min(), "embargo")
    transfer = json.loads((R20/"neuron/transfer.json").read_text())["flip_4"]["choices"]["each"]
    check(tuple(transfer) == fn.TRANSFER, "shared offsets")
    models, diag, times = measure(x)
    offsets = {}
    checked = 0
    for name, (plain, flip) in OLD.items():
        net = models[name]
        check(net.variant == "drop_price" and net.lam == (.01 if name.startswith("tanh") else 16))
        out = {}
        for old, mode in ((plain,"full"),(flip,"flip")):
            saved = prior["arms"][old]
            selection = saved["selection"]
            replayed, counts = jc.menu(parts["C"],net,mode)
            check((replayed is None and selection is None) or
                  (replayed is not None and list(replayed)==selection), "historical gate")
            check(counts == saved["counts"], "gate counts")
            out[mode] = selection
            for k in ("F","W_F","X_F","Z_F","A_F"):
                p = parts[k]
                r = jc.summarize(p,jc.decide(p,net,selection,mode))
                row = [r["call"],r["put"],*r["nominal"][:2],r["max_holes"],*r["passes_del_012"],
                       r["second"],r["path_variant_hours"]]
                np.testing.assert_allclose(row,saved["panels"][k],atol=1e-10,rtol=0)
                checked += 1
            errs = jc.mean_error(parts["F"],net)
            for field,v in errs.items():
                check(abs(v-saved["error"][field]) < 1e-10, "old signed errors")
        offsets[name] = out
    check(offsets["gd"] == offsets["residual_bp"] == offsets["direct"], "linear thresholds")
    summary = dict(fit_inputs=len(x.idx), fit_start_utc=str(np.datetime64(int(x.time.min()),"ms")),
                   fit_end_utc=str(np.datetime64(int(x.time.max()),"ms")), source=jc.DIGEST,
                   offsets=offsets, common_transfer=transfer, checked_old_panel_summaries=checked,
                   linear_diagnostics={k:diag[k] for k in ORDER}, fit_objective=quality(x,models))
    return models, parts, summary, times
