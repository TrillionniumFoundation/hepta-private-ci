"""Two-layer analytic channel derivatives, BPTT, and readout editing on digits."""
import argparse
import hashlib
import json
import time
from pathlib import Path
import numpy as np
from scipy.special import ndtr
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

from boundary_digits import (DRIFT, EDIT_RIDGE, HORIZON, NU, PARENT_RIDGE, SEEDS, VOL, WIDTH,
                             accuracy, channels, parameters, ridge, sequence, split)

LRS = [0.0003, 0.0015, 0.0075]
CHECKPOINTS = [1, 4, 12, 32, 96, 256]
ENCODER_PENALTY = 0.01


def channel_derivatives(margin):
    x = np.maximum(margin, 0)
    sd = VOL * np.sqrt(HORIZON)
    a = (-x - DRIFT * HORIZON) / sd
    b = (-x + DRIFT * HORIZON) / sd
    k = -2 * DRIFT / VOL**2
    phi_a = np.exp(-0.5*a*a) / np.sqrt(2*np.pi)
    phi_b = np.exp(-0.5*b*b) / np.sqrt(2*np.pi)
    de = (1 - 1/NU) * (np.exp(-x) - np.exp((NU - 1)*x))
    dp = -phi_a/sd + np.exp(k*x)*(k*ndtr(b) - phi_b/sd)
    return np.where(margin > 0, de, 0), np.where(margin > 0, dp, 0)


def encoder(inputs, weights, tape=False):
    traces = []
    shape = None
    for layer in range(2):
        wv, wb = weights[2*layer:2*layer+2]
        u, v = inputs @ wv, inputs @ wb
        h, p = np.zeros_like(u[:, 0]), np.zeros_like(v[:, 0])
        outputs, margins = [], []
        for t in range(u.shape[1]):
            log_v = 0.25 + 0.75 * u[:, t] + 0.35 * h
            log_b = 0.4 * v[:, t] + 0.35 * (p - 0.5)
            m = log_v - log_b
            h, p = channels(m)
            pair = (log_b, m) if layer == 0 else (h, p)
            outputs.append(np.concatenate(pair, axis=-1))
            if tape:
                margins.append(m)
        if tape:
            traces.append((inputs, np.stack(margins, axis=1), wv, wb))
        inputs = np.stack(outputs, axis=1)
        shape = inputs.shape
    return inputs.reshape(shape[0], -1), traces


def backward(upstream, traces):
    grads = []
    for layer in (1, 0):
        inputs, margins, wv, wb = traces[layer]
        de, dp = channel_derivatives(margins)
        up1, up2 = np.split(upstream.reshape(len(inputs), inputs.shape[1], -1), 2, axis=-1)
        ah, ap = np.zeros_like(margins[:,0]), np.zeros_like(margins[:,0])
        ups, us = [], []
        for t in reversed(range(inputs.shape[1])):
            if layer == 1:
                dm = (up1[:,t] + ah)*de[:,t] + (up2[:,t] + ap)*dp[:,t]
                db = -dm
            else:
                dm = up2[:,t] + ah*de[:,t] + ap*dp[:,t]
                db = up1[:,t] - dm
            ah, ap = 0.35*dm, 0.35*db
            ups.append(0.75*dm)
            us.append(0.4*db)
        dv = np.stack(ups[::-1], axis=1).reshape(-1, wv.shape[1])
        db = np.stack(us[::-1], axis=1).reshape(-1, wb.shape[1])
        inputs_flat = inputs.reshape(-1, inputs.shape[-1])
        grads[:0] = [inputs_flat.T @ dv, inputs_flat.T @ db]
        upstream = (dv @ wv.T + db @ wb.T).reshape(inputs.shape)
    return grads


def gradient_check():
    rng = np.random.default_rng(4321)
    seq = rng.normal(size=(3, 5, 8))
    weights = [*parameters(rng, 8, 4)[:2], *parameters(rng, 8, 4)[:2]]
    values, tape = encoder(seq, weights, True)
    cotangent = rng.normal(size=values.shape)
    g = backward(cotangent, tape)
    out = []
    for _ in range(12):
        d = [rng.normal(size=w.shape) for w in weights]
        analytic = sum(np.sum(v*z) for v,z in zip(g,d))
        step = 1e-6
        perturbed = [encoder(seq, [w+s*step*v for w,v in zip(weights,d)])[0] for s in (1,-1)]
        numeric = np.sum(cotangent*(perturbed[0]-perturbed[1]))/(2*step)
        out.append({"analytic": float(analytic), "numeric": float(numeric),
                    "relative_error": float(abs(analytic-numeric)/max(abs(analytic),abs(numeric),1e-10))})
    return out


def std_features(raw, mean, sd):
    z = (raw - mean) / sd
    return np.column_stack((z, np.ones(len(z))))


def one_split(images, labels, seed):
    rng = np.random.default_rng(seed)
    g = split(labels, seed)
    w = [*parameters(rng, 8, WIDTH)[:2], *parameters(rng, WIDTH*2, WIDTH)[:2]]
    fit = sequence(images[g["old_fit"]])
    raw_fit = encoder(fit, w)[0]
    # Predeclared 0.05 parent-scale floor for joint optimization across domains.
    mu, sd = raw_fit.mean(axis=0), np.maximum(raw_fit.std(axis=0), 0.05)
    yf = np.eye(10)[labels[g["old_fit"]]]
    z_fit = std_features(raw_fit, mu, sd)
    head = ridge(z_fit, yf, PARENT_RIDGE)
    old_anchor_idx = rng.choice(len(fit), 150, replace=False)
    edit_raw = sequence(images[g["edit"]], shift=True)
    training = np.concatenate((edit_raw, fit[old_anchor_idx]))
    goals = np.vstack((np.eye(10)[labels[g["edit"]]], z_fit[old_anchor_idx] @ head))
    old_new_val = [sequence(images[g["old_val"]]), sequence(images[g["shift_val"]], shift=True)]
    old_new_test = [sequence(images[g["old_test"]]), sequence(images[g["shift_test"]], shift=True)]

    def scores(p, split_seqs, group_suffix):
        # Validation and test domains have the same group size within each split only for validation.
        counts = [len(s) for s in split_seqs]
        valraw = encoder(np.concatenate(split_seqs), p[:-1])[0]
        predictions = np.split(std_features(valraw, mu, sd) @ p[-1], np.cumsum(counts)[:-1])
        return [accuracy(pred, labels[g[domain+"_"+group_suffix]])
                for pred, domain in zip(predictions, ("old","shift"))]

    pred_parent = scores(w + [head], old_new_test, "test")
    start = time.perf_counter()
    # Anchors use the same cached parent features as in the BP loss. Charge all
    # edit/anchor encodings needed to form the solve for a conservative cold edit.
    z = std_features(encoder(training, w)[0], mu, sd)
    delta = ridge(z, goals - z @ head, EDIT_RIDGE/2)
    direct_s = time.perf_counter() - start
    direct_p = w + [head+delta]
    ret = {"seed": seed, "parent_test": pred_parent,
           "direct":{"update_s": direct_s, "validation": scores(direct_p, old_new_val, "val"),
                     "test": scores(direct_p, old_new_test, "test")}}

    for method in ("joint_from_parent", "joint_after_direct"):
        # Validation score is mean accuracy across the untouched and target domains.
        # Candidate includes step zero, preventing an unnecessary gradient update.
        init_head = head if method == "joint_from_parent" else head + delta
        start = time.perf_counter()
        initial = w + [init_head]
        best = (np.mean(scores(initial, old_new_val, "val")), 0, None, initial, 0.0)
        for lr in LRS:
            update_elapsed = 0.0
            p = [a.copy() for a in initial]
            mom = [np.zeros_like(a) for a in p]
            vel = [np.zeros_like(a) for a in p]
            for t in range(1, CHECKPOINTS[-1]+1):
                iteration_start = time.perf_counter()
                raw, tr = encoder(training, p[:-1], True)
                z = std_features(raw, mu, sd)
                # Objective matches the convex head loss if encoder weights stay fixed.
                err = (z @ p[-1] - goals) / len(edit_raw)
                dh = z.T @ err + EDIT_RIDGE*(p[-1]-head)
                pre = err @ p[-1][:-1].T / sd
                dw = backward(pre, tr)
                grad = [a + ENCODER_PENALTY*(v-u) for a,v,u in zip(dw,p[:-1],w)] + [dh]
                for i in range(len(p)):
                    mom[i] = 0.9*mom[i] + 0.1*grad[i]
                    vel[i] = 0.999*vel[i] + 0.001*grad[i]**2
                    p[i] -= lr * (mom[i]/(1-0.9**t)) / (np.sqrt(vel[i]/(1-0.999**t))+1e-8)
                update_elapsed += time.perf_counter() - iteration_start
                if t in CHECKPOINTS:
                    acc = scores(p, old_new_val, "val")
                    if np.mean(acc) > best[0] + 1e-15:
                        best = (np.mean(acc), t, lr, [a.copy() for a in p], update_elapsed)
        search_s = time.perf_counter()-start + (direct_s if method=="joint_after_direct" else 0)
        _, t, lr, best_p, chosen_elapsed = best
        ret[method] = {"selected_step": t,"selected_lr": lr,"search_s":search_s,
                       "selected_path_s": chosen_elapsed + (direct_s if method=="joint_after_direct" else 0),
                       "validation":scores(best_p,old_new_val,"val"),
                       "test":scores(best_p,old_new_test,"test"),
                       "encoder_displacement":float(np.sqrt(sum(np.sum((a-b)**2)
                        for a,b in zip(best_p[:-1],w))))}
    print(seed, {m: ret[m]["test"] for m in ("direct","joint_from_parent","joint_after_direct")},flush=True)
    return ret


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("joint_boundary_bp_results.json"))
    parser.add_argument("--seeds", type=int, default=len(SEEDS), choices=range(1,len(SEEDS)+1))
    args = parser.parse_args()
    digits = load_digits()
    with threadpool_limits(limits=1):
        gradcheck = gradient_check()
        assert max(r["relative_error"] for r in gradcheck) < 1e-6
        rows = [one_split(digits.images,digits.target,seed) for seed in SEEDS[:args.seeds]]
    imports_path = Path(__file__).with_name("boundary_digits.py")
    doc = {"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "import_sha256":hashlib.sha256(imports_path.read_bytes()).hexdigest(),"gradient_check":gradcheck,
           "rows":rows, "means":{m:np.mean([r[m]["test"] for r in rows],axis=0).tolist()
               for m in ("direct","joint_from_parent","joint_after_direct")}}
    args.output.write_text(json.dumps(doc, indent=2)+"\n")

if __name__ == "__main__":
    main()
