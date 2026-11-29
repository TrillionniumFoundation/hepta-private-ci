"""A forward-score moment edit and prespecified comparators on three frozen heads."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import time

import numpy as np
from scipy.sparse.linalg import LinearOperator, cg


ARMS = ("moment", "wrong", "unprotected", "random", "gradient", "adam128")
SEEDS = (137, 311, 557)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, allow_nan=False, sort_keys=True, indent=1)
        stream.write("\n")


def sym(matrix):
    return (matrix + matrix.T) * .5


def unit_rows(matrix):
    norm = np.linalg.norm(matrix, axis=1, keepdims=True)
    if np.any(norm <= 1e-12):
        raise ValueError("singular normalization")
    return matrix / norm


def normal_solve(a, b, residual, weights):
    """Solve on symmetric matrices; weights assign each included group unit mass."""
    n, d = a.shape
    if weights.shape != (n,):
        raise ValueError("weight shape")
    # B is centered over classes because additive row offsets leave softmax fixed.
    b = b - b.mean(axis=0)
    ca = a.T @ (weights[:, None] * a)
    cb = b.T @ b
    ridge = .001 * np.trace(ca) * np.trace(cb) / d**2
    rhs = sym(a.T @ (weights[:, None] * residual) @ b) / 12
    def apply(flat):
        h = flat.reshape(d, d)
        return (sym(ca @ sym(h) @ cb) + ridge * h).ravel()
    system = LinearOperator((d*d, d*d), matvec=apply, dtype=float)
    iterations = 0
    def count(_):
        nonlocal iterations
        iterations += 1
    solution, status = cg(system, rhs.ravel(), atol=0., rtol=1e-8,
                          maxiter=10000, callback=count)
    relative = np.linalg.norm(apply(solution) - rhs.ravel()) / max(np.linalg.norm(rhs), 1e-30)
    if status != 0 or relative > 1.1e-8:
        raise ArithmeticError(("normal solve", status, relative))
    return sym(solution.reshape(d, d)), {"iterations": iterations, "relative_residual": float(relative),
                                         "ridge": float(ridge)}


def positive_root(metric):
    eig, vec = np.linalg.eigh(sym(metric))
    if eig.min() <= 0:
        raise ValueError("parent metric is not positive definite")
    return (vec * np.sqrt(eig)) @ vec.T


def moment_edit(x, text, y, w, arm, seed, core):
    root = positive_root(w @ w.T)
    orientation = np.linalg.solve(root, w)
    a, b = unit_rows(x @ root), unit_rows(text @ root)
    z = 12 * a @ b.T
    parity = np.max(np.abs(z - core.scores(x, text, w)))
    if parity > 2e-8:
        raise ValueError(("parent metric score parity", parity))
    mask = y < 36
    labels = y.copy()
    if arm == "wrong":
        labels[mask] = 6 * (labels[mask] // 6) + (labels[mask] + 1) % 6
    weights = np.where(mask, 1. / mask.sum(), float(arm != "unprotected") / (~mask).sum())
    if arm == "random":
        h = sym(np.random.default_rng(20661129 + seed).normal(size=root.shape))
        h /= np.linalg.norm(h, ord=2)
        diagnostics = {}
    else:
        residual = np.zeros_like(z)
        residual[mask] = -2 * core.softmax(z[mask])
        residual[np.flatnonzero(mask), labels[mask]] += 2
        h, diagnostics = normal_solve(a, b, residual, weights)
    eig, vec = np.linalg.eigh(h)
    clipped = np.clip(1 + eig, .05, 5.)
    root_correction = (vec * np.sqrt(clipped)) @ vec.T
    diagnostics.update({"min_eigenvalue_H": float(eig.min()), "max_eigenvalue_H": float(eig.max()),
                        "clipped": int(np.count_nonzero(clipped != 1 + eig)), "score_parity": float(parity)})
    return root @ root_correction @ orientation - w, diagnostics


def fp32_integer_units(w):
    """Each finite binary32 is an integer times 2**-149, including subnormals."""
    bits = np.ascontiguousarray(w, dtype=np.float32).view(np.uint32)
    exponent = ((bits >> 23) & 255).astype(np.int32)
    if np.any(exponent == 255):
        raise ValueError("nonfinite head")
    fraction = (bits & 0x7fffff).astype(np.int64)
    significand = np.where(exponent == 0, fraction, fraction + (1 << 23))
    signed = np.where(bits >> 31, -significand, significand)
    return np.left_shift(signed.astype(object), np.maximum(0, exponent-1).astype(object))


def admitted(candidate, parent):
    diff = fp32_integer_units(candidate) - parent
    return bool(25 * np.sum(diff*diff) <= np.sum(parent*parent))


def read_member(path, seed, member, pins):
    with tarfile.open(path, "r:") as archive:
        data = archive.extractfile(member).read()
    if digest(data) != pins["inputs"][str(seed)][member]:
        raise ValueError(("member digest", seed, member))
    if member == "parent.pt":
        return
    with np.load(io.BytesIO(data), allow_pickle=False) as z:
        return {k:z[k] for k in z.files}


def fit(args, core, round2, pins, archives):
    args.output.mkdir(parents=True, exist_ok=False)
    weights, report = {}, {}
    for seed in SEEDS:
        t0 = time.perf_counter()
        path = args.inputs / archives[str(seed)]["file"]
        if digest(path.read_bytes()) != archives[str(seed)]["sha256"]:
            raise ValueError(("archive SHA-256", seed))
        read_member(path, seed, "parent.pt", pins)
        data = read_member(path, seed, "basis.npz", pins)
        x, text, w, dev = [data[k].astype(float) for k in ("train","text","W0","dev")]
        y, dy = data["train_y"], data["dev_y"]
        pi = fp32_integer_units(w)
        weights[f"{seed}/parent"] = w.astype(np.float32)
        report[str(seed)] = {"load_s":time.perf_counter()-t0, "arms":{}}
        for arm in ARMS:
            start = time.perf_counter()
            info = {}
            if arm == "adam128":
                delta, _, _, info = round2.train_bp(x, text, y, w, None, "function", 0.)
            elif arm == "gradient":
                reference = core.softmax(core.scores(x, text, w))
                _, grad = core.objective_gradient(x, text, y, w, w, reference)
                delta = -grad
            else:
                delta, info = moment_edit(x, text, y, w, arm, seed, core)
            if arm != "adam128":
                delta *= .19999 * np.linalg.norm(w) / np.linalg.norm(delta)
            fit_s = time.perf_counter() - start
            selection = time.perf_counter()
            choices = [(str(scale), (w+scale*delta).astype(np.float32))
                       for scale in (0.,.25,.5,1.)]
            decisions = {name:admitted(value,pi) for name,value in choices}
            eligible = [(name, value) for name,value in choices if decisions[name]]
            selected, result = core.choose(dev, text, dy, w, eligible)
            weights[f"{seed}/{arm}"] = selected
            report[str(seed)]["arms"][arm] = {"fit_s":fit_s, "select_s":time.perf_counter()-selection,
                                              "solver":info, "exact_F32_admission":decisions, "dev":result}
    np.savez_compressed(args.output/"heads.npz", **weights)
    dump(args.output/"seal.json", {"heads_sha256":digest((args.output/"heads.npz").read_bytes()),
                                   "source_sha256":digest(Path(__file__).read_bytes()), "fit":report})


def confirm(args, core, pins, archives):
    seal=json.loads((args.output/"seal.json").read_text())
    path=args.output/"heads.npz"
    if digest(path.read_bytes()) != seal["heads_sha256"] or digest(Path(__file__).read_bytes()) != seal["source_sha256"]:
        raise ValueError("seal mismatch")
    records, contrasts = {}, {}
    ids = None
    with np.load(path,allow_pickle=False) as weights:
        for seed in SEEDS:
            t0=time.perf_counter()
            data=read_member(args.inputs/archives[str(seed)]["file"],seed,"held.npz",pins)
            if ids is not None and (not np.array_equal(ids,data["held_ids"]) or not np.array_equal(y,data["held_y"])):
                raise ValueError("held order")
            x, text, y, ids = data["held"].astype(float),data["text"].astype(float),data["held_y"],data["held_ids"]
            parent=core.metrics(core.scores(x,text,weights[f"{seed}/parent"].astype(float)),y)
            records[str(seed)]={"parent":parent, "arms":{}}
            for arm in ARMS:
                z=core.scores(x,text,weights[f"{seed}/{arm}"].astype(float))
                m=core.metrics(z,y)
                contrasts[seed,arm]=-core.logsoftmax(z)[np.arange(len(y)),y]
                choice=seal["fit"][str(seed)]["arms"][arm]["dev"]
                dev=choice["candidates"][choice["index"]]["quality_pass"]
                held=core.quality_pass(m,parent)
                records[str(seed)]["arms"][arm]={"metrics":m,"chosen":choice["name"],
                    "dev_pass":dev,"held_pass":held,"joint_pass":bool(dev and held),
                    "target_gain":parent["new"]["nll"]-m["new"]["nll"],
                    "protected_nll_change":m["old"]["nll"]-parent["old"]["nll"],
                    "protected_top1_change":m["old"]["top1"]-parent["old"]["top1"]}
            records[str(seed)]["confirm_s"]=time.perf_counter()-t0
    actors=np.array([v.split("_")[0] for v in ids])
    unique=np.unique(actors)
    rng=np.random.default_rng(229711)
    draws=rng.integers(len(unique),size=(4000,len(unique)))
    intervals={}
    for arm in ARMS[1:]:
        diff=np.mean([contrasts[seed,"moment"]-contrasts[seed,arm] for seed in SEEDS],axis=0)
        mask=y<36
        n=np.array([np.sum(mask&(actors==a)) for a in unique])
        sums=np.array([np.sum(diff[mask&(actors==a)]) for a in unique])
        boot=sums[draws].sum(1)/n[draws].sum(1)
        intervals[arm]={"mean":float(diff[mask].mean()),"interval":np.quantile(boot,[.025,.975]).tolist()}
    dump(args.output/"held.json",{"seeds":records,"unique_actors":len(unique),"rows":len(ids),
          "seal_sha256":digest((args.output/"seal.json").read_bytes()),"moment_minus_other_target_actor_bootstrap":intervals})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("fit","confirm","numerical"))
    parser.add_argument("--inputs",type=Path,default=Path("inputs"))
    parser.add_argument("--upstream",type=Path,default=Path(__file__).resolve().parents[1]/"wsp_real_labels_20261129")
    parser.add_argument("--output",type=Path,default=Path("output"))
    args=parser.parse_args()
    sys.path.insert(0,str(args.upstream.resolve()))
    import core
    import round2
    if args.mode=="numerical":
        rng=np.random.default_rng(911)
        a,b=rng.normal(size=(25,4)),rng.normal(size=(6,4))
        r=rng.normal(size=(25,6));w=np.ones(25)/25
        h,stats=normal_solve(a,b,r,w)
        b-=b.mean(0)
        left=12*a@h@b.T-r
        grad=sym(a.T@(w[:,None]*left)@b)/12+stats["ridge"]*h
        assert np.linalg.norm(grad)<1e-7
        parent=np.array([1.25,0.],dtype=np.float32)
        boundary=np.array([1.5,0.],dtype=np.float32)
        assert admitted(boundary,fp32_integer_units(parent))
        boundary[0]=np.nextafter(boundary[0],np.float32(2))
        assert not admitted(boundary,fp32_integer_units(parent))
        print(json.dumps({"normal_equation_residual":float(np.linalg.norm(grad)),**stats}))
        return
    pins=json.loads((args.upstream/"ROUND2_PROTOCOL.json").read_text())
    archives=json.loads((args.upstream/"INPUT_SOURCES.json").read_text())
    if args.mode=="fit":
        fit(args,core,round2,pins,archives)
    else:
        confirm(args,core,pins,archives)


if __name__=="__main__":
    main()
