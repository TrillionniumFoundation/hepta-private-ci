#!/usr/bin/env python3
"""Independent replay of Takehi et al.'s public car edit and Qwen scoring logs.

Requires Python 3.10+ and NumPy. Pass the root of RikiyaT/lm_understand-logs at
4d09ba6d6a7e891dd8063974dfe81b3d78e3494f. Does not execute any external code.
No game simulation, Qwen generation, or trading data is used.
"""
import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path
import numpy as np

REF = "4d09ba6d6a7e891dd8063974dfe81b3d78e3494f"
SEED = 20261213
CAR = "exp4_fix_car/"
MATH = "exp8_math/"
PATH = MATH + "runs/p50c/"
LAYERS = ("embed", "actor0", "actor1", "actor2", "actor3", "actor4", "actor_head")
DATA_SHA = "f02948b7657c904f68c56af10b226594228e2996fcab081937302f4fa2dffb9a"


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


class Inputs:
    def __init__(self, root):
        self.root = root
        self.hashes = {}

    def read(self, name):
        data = (self.root / name).read_bytes()
        self.hashes[name] = hashlib.sha256(data).hexdigest()
        return data

    def text(self, name):
        return self.read(name).decode("utf-8")

    def json(self, name):
        return json.loads(self.read(name))

    def npz(self, name):
        with np.load(io.BytesIO(self.read(name)), allow_pickle=False) as arr:
            return {k: arr[k] for k in arr.files}

    def digest(self):
        return hashlib.sha256(json.dumps(self.hashes, sort_keys=True).encode()).hexdigest()


def car_baseline(data):
    """Map original PPO actor to the exact quantization shown to the editor."""
    orig = data.npz(CAR + "networks/ppo_final_seed0.npz")
    lines = data.text(CAR + "runs/oneshot_repair/reply/prompt.txt").splitlines()
    base = {}
    for i, line in enumerate(lines):
        m = re.match(r'([\w.]+) \(([\d x]+)\), scale (1e-\d):', line)
        if not m:
            continue
        name, sizes, scale = m.groups()
        layer, kind = name.split(".")
        sizes = tuple(map(int, sizes.split(" x ")))
        prefix = "params/GeneralActorCriticRNN_0/"
        if layer == "embed":
            prefix = "params/"
        elif layer != "actor_head":
            prefix += f"DenseAndActivation_{layer[-1]}/"
        src = orig[prefix + "Dense_0/" + {"W": "kernel", "b": "bias"}[kind]]
        if kind == "W":
            shown = [lines[i + 1 + r].split(": ")[1] for r in range(sizes[0])]
        else:
            shown = [lines[i + 1]]
        nums = np.fromstring(" ".join(shown), dtype=np.int32, sep=" ").reshape(sizes)
        rounded = np.rint(src.astype(float) / float(scale))
        check(np.array_equal(rounded, nums), f"prompt rounding mismatch {name}")
        base[name] = nums * float(scale)
    check(set(base) == {l+"."+s for l in LAYERS for s in ("W", "b")}, "actor keys")
    return base


def axis(s):
    if s == ":":
        return slice(None)
    if ":" in s:
        return slice(*map(int, s.split(":")))
    return int(s)


def car_replay(base, answer):
    """Parse only numeric array assignments. Do not evaluate the model reply."""
    result = {name: w.copy() for name, w in base.items()}
    n, writes = 0, 0
    for line in answer.split("```edits\n", 1)[1].split("```", 1)[0].splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"([\w.]+)\[([\d:, ]+)\] ([-+]?=) ([-\d, .\[\]]+)", line)
        check(m is not None, "unexpected edit syntax")
        name, indices, op, rhs = m.groups()
        key = tuple(axis(a.strip()) for a in indices.split(","))
        current = result[name][key]
        v = np.array(json.loads(rhs), dtype=float)
        if op == "+=":
            v = current + v
        elif op == "-=":
            v = current - v
        check(np.isfinite(v).all(), "non-finite edit")
        result[name][key] = v
        n += 1
        writes += current.size
    return result, n, writes


def car_hidden(params, x):
    h = x
    for l in LAYERS[:-1]:
        h = h @ params[l + ".W"] + params[l + ".b"]
        if l == "embed":
            h = np.maximum(h, 0)
        else:
            h = np.tanh(h)
    return h


def car_logits(params, x):
    h = car_hidden(params, x)
    return h @ params["actor_head.W"][:, :3] + params["actor_head.b"][:3]


def car_bounds(params, lo3, hi3, action):
    """Float64 interval bound for each competing logit difference."""
    lo = np.full(679, -10.)
    hi = -lo
    lo[[52, 54, 234]], hi[[52, 54, 234]] = lo3, hi3
    for l in LAYERS[:-1]:
        w, b = params[l + ".W"], params[l + ".b"]
        p, n = np.maximum(w, 0), np.minimum(w, 0)
        f = (lambda a: np.maximum(a, 0)) if l == "embed" else np.tanh
        lo, hi = f(lo @ p + hi @ n + b), f(hi @ p + lo @ n + b)
    w, b = params["actor_head.W"], params["actor_head.b"]
    lower = []
    for k in range(3):
        if k != action:
            d = w[:, action] - w[:, k]
            lower.append(b[action] - b[k] + np.minimum(d * lo, d * hi).sum())
    return float(min(lower))


def car_audit(data):
    base = car_baseline(data)
    expected = data.npz(CAR + "networks/edited_actor.npz")
    edit, n, writes = car_replay(base, data.text(CAR+"runs/oneshot_repair/reply/answer.md"))
    check(set(expected) == set(edit), "edited keys")
    check(all(np.array_equal(edit[k], expected[k]) for k in edit), "replay mismatch")
    changed = {k: int(np.count_nonzero(edit[k] != base[k])) for k in edit}
    norm = np.sqrt(sum(np.sum((edit[k] - base[k])**2) for k in base)
                   / sum(np.sum(v**2) for v in base.values()))
    check((n, writes, sum(changed.values())) == (51, 6318, 6073), "car edit counts")
    boxes = [
        ([2.6, 0., 2.3], [3.6, 1., 3.4], 2),
        ([3.9, 0., 3.6], [4.1, 1., 3.9], 1),
        ([1.5, -4., 1.2], [3.7, -2., 3.5], 1),
    ]
    rng = np.random.default_rng(SEED)
    x = np.zeros((3, 256, 679))
    for batch, (lo, hi, _) in zip(x, boxes):
        batch[:, [52, 54, 234]] = rng.uniform(lo, hi, size=(len(batch), 3))
    probes = x.reshape(-1, 679)
    labels = np.repeat([j for _, _, j in boxes], 256)
    arms = {"base": base, "replayed": edit}
    for layer in LAYERS:
        arms["restore_" + layer] = {
            k: (base[k] if k.split(".")[0] == layer else v) for k, v in edit.items()}
    arms["head_only"] = {k: (edit[k] if k.startswith("actor_head.") else v)
                         for k, v in base.items()}
    metrics = {}
    for name, params in arms.items():
        out = car_logits(params, probes)
        correct = out.argmax(axis=1) == labels
        metrics[name] = {
            "action_hits_per_256": correct.reshape(3, -1).sum(1).tolist(),
            "box_lower_margins_float64": [car_bounds(params, *box) for box in boxes]}
    check(min(metrics["replayed"]["action_hits_per_256"]) == 256, "probe reproduction")
    return {"all_tensors_equal": len(edit), "entries": sum(v.size for v in edit.values()),
            "statements": n, "writes": writes, "changed": sum(changed.values()),
            "relative_l2": float(norm), "changed_per_tensor": changed,
            "scope": "3 analytical action tests, no simulator. Only indices 52,54,234 vary "
                     "in point probes. In interval analysis all others vary over [-10,10].",
            "box_lo_hi_action": boxes, "probes": metrics,
            "controls": controls(base, edit, probes, labels, boxes),
            "repeat": repeat(base, edit, boxes)}



def reindex(weights, permutations):
    out = {k: v.copy() for k, v in weights.items()}
    for l, nxt, p in zip(LAYERS, LAYERS[1:], permutations):
        out[l+".W"] = out[l+".W"][:, p]
        out[l+".b"] = out[l+".b"][p]
        out[nxt+".W"] = out[nxt+".W"][p, :]
    return out


def controls(base, edit, probes, labels, boxes):
    """Fixed hand-defined probes. They test the installed rule, not game performance."""
    rng = np.random.default_rng(SEED + 1)

    def off(n):
        x = np.zeros((n, 679))
        x[:, [52, 54, 234]] = rng.uniform([.7, -4., .4], [1., 1., .8], size=(n, 3))
        return x

    train = off(192)
    val = off(384)
    test = off(768)
    raw = car_logits(base, test)
    original = car_logits(base, probes)
    expected = car_logits(edit, probes)
    y = car_logits(base, train) - car_logits(edit, train)
    x = car_hidden(edit, train)[:, :126]
    # Learn only an additive correction to the retained 126 rows of the 3-logit head.
    # y is an original-policy reference. No target action labels enter this fit.
    def apply(correction):
        out = {k: w.copy() for k, w in edit.items()}
        out["actor_head.W"][:126, :3] += correction
        return out

    def choose(candidates):
        target = car_logits(base, val)
        trials = []
        scores = []
        for config, correction in candidates:
            trial = apply(correction)
            lo = min(car_bounds(trial, *box) for box in boxes)
            loss = float(np.mean((car_logits(trial, val) - target)**2))
            trials.append((loss if lo > 0 else float("inf"), config, trial))
            scores.append([config, loss, lo])
        loss, config, trial = min(trials, key=lambda item: item[0])
        return (config, trial, scores) if np.isfinite(loss) else ("reject", edit, scores)

    def adam(lr):
        w = np.zeros((126, 3))
        m, v = np.zeros_like(w), np.zeros_like(w)
        for i in range(1, 251):
            g = (2. / y.size) * x.T @ (x @ w - y)
            m, v = .9*m + .1*g, .999*v + .001*g*g
            w -= lr * (m/(1-.9**i)) / (np.sqrt(v/(1-.999**i)) + 1e-8)
        return w

    a = x.T @ x / x.shape[0]
    b = x.T @ y / x.shape[0]
    ridge = choose((lam, np.linalg.solve(a + lam*np.eye(126), b))
                   for lam in (1e-6, 1e-4, 1e-2, 1.))
    trained = choose((lr, adam(lr)) for lr in (.001, .01, .1, .5))

    def prob(z):
        w = np.exp(z - z.max(axis=1, keepdims=True))
        return w / w.sum(axis=1, keepdims=True)

    scores = {}
    jittered = test + rng.uniform(-0.05, 0.05, test.shape)
    jittered[:, [52, 54, 234]] = test[:, [52, 54, 234]]
    raw_jitter = car_logits(base, jittered)
    for name, (conf, model, trials) in {
            "replayed": (None, edit, []), "replayed_plus_ridge": ridge,
            "replayed_plus_adam": trained}.items():
        post = car_logits(model, test)
        noise = car_logits(model, jittered)
        scores[name] = {
            "setting": conf, "validation_config_mse_lower_margin": trials,
            "off_flips": int((raw.argmax(1) != post.argmax(1)).sum()),
            "off_logit_mse": float(np.mean((raw-post)**2)),
            "off_mean_tv": float(abs(prob(raw)-prob(post)).sum(1).mean()*.5),
            "off_jitter_flips": int((raw_jitter.argmax(1) != noise.argmax(1)).sum()),
            "off_jitter_mean_tv": float(abs(prob(raw_jitter)-prob(noise)).sum(1).mean()*.5),
            "on_hits": int((car_logits(model, probes).argmax(1)==labels).sum()),
            "min_lower_margin": min(car_bounds(model, *box) for box in boxes)}
    hit, err0, err1 = [], [], []
    delta = {k: edit[k]-v for k, v in base.items()}
    for _ in range(16):
        p = [rng.permutation(128) for _ in range(6)]
        same_fn = reindex(base, p)
        mapped = reindex(edit, p)
        blind = {k: same_fn[k]+delta[k] for k in base}
        err0.append(float(abs(car_logits(same_fn, probes)-original).max()))
        err1.append(float(abs(car_logits(mapped, probes)-expected).max()))
        hit.append(int((car_logits(blind, probes).argmax(1)==labels).sum()))
    check(max(err0+err1)<1e-9, "hidden permutation changed logits")
    return {
        "scope": "Synthetic off-trigger support. Original-policy targets. Train/val/test "
                 "192/384/768. Jitter adds uniform noise in [-.05,.05] on the other 676 inputs. "
                 "Same four-config selection count. Positive interval margin then minimum "
                 "validation logit MSE. Adam 250 steps per config, ridge one solve. "
                 "Neither the simulator nor a new PPO run is involved.",
        "retention": scores,
        "permutations": {"naive_delta_hits_per_768": hit,
                         "naive_mean_fraction": float(np.mean(hit)/len(labels)),
                         "max_base_abs_error": max(err0), "max_remapped_abs_error": max(err1)}}


def repeat(base, edit, boxes):
    """Exploratory follow-up on fresh probes with matched validation counts."""
    seeds = list(range(20270001, 20270013))
    settings = [0., .025, .05, .20]
    names = ["replayed", "ridge_clean", "adam_clean", "ridge_mix", "adam_mix"]
    results = {k: [] for k in names}
    chosen = {k: [] for k in names[1:]}
    for seed in seeds:
        rng = np.random.default_rng(seed)

        def sample(count, amplitude):
            x = rng.uniform(-1., 1., (count, 679))
            x *= amplitude
            x[:, [52, 54, 234]] = rng.uniform([.7, -4., .4], [1., 1., .8], size=(count, 3))
            return x

        def measures(z):
            return car_hidden(edit, z)[:, :126], car_logits(base, z), car_logits(edit, z)

        x_clean = sample(256, 0.)
        x_mix = np.concatenate([x_clean[:128], sample(128, .05)])
        val, goal, start = measures(np.concatenate([sample(256, 0.), sample(256, .05)]))
        trials = {"replayed": np.zeros((126, 3))}

        def select(candidates, key):
            best = float("inf")
            for config, w in candidates:
                loss = float(np.mean((val @ w + start - goal)**2))
                if loss >= best:
                    continue
                mod = dict(edit)
                mod["actor_head.W"] = edit["actor_head.W"].copy()
                mod["actor_head.W"][:126, :3] += w
                margin = min(car_bounds(mod, *b) for b in boxes)
                if margin > 0:
                    best, spec, trials[key] = loss, [config, margin], w.copy()
            if not np.isfinite(best):
                spec, trials[key] = ["reject", 0], trials["replayed"]
            chosen[key].append(spec)

        for mode, train in [("clean", x_clean), ("mix", x_mix)]:
            x, a, b = measures(train)
            y = a-b
            gram, rhs = (x.T @ x)/len(x), (x.T @ y)/len(x)
            ridge = ((reg, np.linalg.solve(gram + reg * np.eye(126), rhs))
                     for reg in (1e-8, 1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1))
            select(ridge, "ridge_"+mode)

            def adam():
                for lr in (.001, .01, .1, .5):
                    w = np.zeros((126, 3))
                    m, v = np.zeros_like(w), np.zeros_like(w)
                    for i in range(1, 2501):
                        # Exact gradient for the linear head using cached second moments.
                        g = (2. / 3) * (gram @ w - rhs)
                        m, v = .9*m + .1*g, .999*v + .001*g*g
                        w -= lr * (m/(1-.9**i)) / (np.sqrt(v/(1-.999**i)) + 1e-8)
                        if i in (250, 2500):
                            yield [lr, i], w.copy()
            select(adam(), "adam_"+mode)

        tests = [measures(sample(512, amp)) for amp in settings]
        for key, w in trials.items():
            results[key].append([int(np.count_nonzero(goal.argmax(1)!=(start+x@w).argmax(1)))
                                 for x, goal, start in tests])
    mean = {name: (np.mean(rows, axis=0) / 512).tolist() for name, rows in results.items()}
    differences = {}
    for mode in ("mix", "clean"):
        d = (np.array(results["ridge_"+mode])-np.array(results["adam_"+mode])) * (100./512)
        gen = np.random.default_rng(SEED)
        boot = d[gen.integers(0, len(d), size=(20000, len(d)))].mean(1)
        differences[mode] = {"ridge_minus_adam_pp": d.mean(0).tolist(),
                             "paired_95_pp": np.percentile(boot, [2.5, 97.5], axis=0).tolist()}
    return {"scope": "Fresh synthetic probes only. 12 seeds in a fixed checkpoint. "
                     "256 clean or 128 clean plus 128 jittered training. Shared 512 validation "
                     "points half clean, half jittered by .05. 8 configurations per arm. "
                     "Select smallest validation logit MSE with positive on-box margins. "
                     "512 new examples per jitter level and seed. CIs marginal over seeds.",
            "seeds": seeds, "jitter_levels": settings, "mean_flip_fraction": mean,
            "paired": differences, "flips_by_seed": results,
            "chosen_config_and_min_lower_margin": chosen}


def qwen_patch(data):
    manifest = data.json(PATH+"edit/manifest.json")
    selected = data.json(PATH+"work_notes/frozen_weights_manifest.json")
    diff = data.npz(PATH+"edit/edit.npz")
    entries = []
    for i, meta in enumerate(manifest["tensors"]):
        layer = [15, 19][i]
        check(meta["name"] == f"model.language_model.layers.{layer}.mlp.down_proj.weight",
              "wrong layer")
        check(meta["form"] == "sparse" and meta["shape"] == [1024, 3584], "patch shape")
        ix, val = diff[f"t{i}_idx"], diff[f"t{i}_val"]
        check(ix.dtype == np.int32 and val.dtype == np.uint16, "invalid patch types")
        check(ix.ndim == 1 and ix.shape == val.shape and np.unique(ix).size == ix.size,
              "patch indices")
        rows, cols = np.unravel_index(ix, meta["shape"])
        check(ix.size == meta["changed_entries"], "patch size")
        check(np.unique(cols).tolist() == sorted(selected[str(layer)]["selected_neurons"]),
              "declared and actual columns disagree")
        check(np.unique(cols).size == 64 and np.unique(rows).size == meta["changed_rows"],
              "patch support")
        check(not np.any((val & 0x7F80) == 0x7F80), "non-finite BF16")
        entries.append(dict(layer=layer, changed=ix.size, columns=64,
                            rows=int(np.unique(rows).size), targeted=64*1024))
    check(sum(x["changed"] for x in entries) == manifest["changed_entries_total"] == 130188,
          "total changed entries")
    return {"scope": "Sparse support, BF16 finiteness and writer columns only. "
                     "No Qwen base tensors or generation.", "tensors": entries}


def math_run(data, run):
    result = {}
    cut, length = 0, 0
    for i in range(10):
        path = MATH + f"eval/{run}/parts/math500_s{i}of10/"
        rows = data.json(path+"math500_per_problem.json")
        score = data.json(path+"scores.json")
        protocol = score["_protocol"]
        check(protocol["name"] == "think35" and protocol["thinking"] and
              protocol["sampling"] == {"temperature": 0.6, "top_p": 0.95, "top_k": 20,
                                        "presence_penalty": 1.5, "max_tokens": 32768, "seed": 0},
              "sampling mismatch")
        meta = score["math500"]
        hits = 0
        for r in rows:
            samples = r["correct"]
            check(r["id"] not in result and len(samples) == 4 and set(samples) <= {0, 1},
                  "duplicate problem or invalid outcomes")
            result[r["id"]] = sum(samples) / 4
            hits += sum(samples)
        check(len(rows) == meta["n_problems"] == 50 and hits == meta["ok"] and
              meta["total"] == 200, "score shard mismatch")
        cut += meta["cut"]
        length += meta["tokens_sum"]
    check(len(result) == 500, "incomplete benchmark")
    totals = dict(acc=sum(result.values()) / 500, cut_share=cut / 2000, mean_tokens=length / 2000)
    published = data.json(MATH + f"eval/{run}/merged.json")["math500"]
    check(all(abs(totals[k]-published[k]) < 1e-10 for k in totals), "aggregate mismatch")
    return result, totals


def qwen_scores(data):
    runs = ("unedited", "p10c", "p25c", "p50c")
    scores, metrics = {}, {}
    for run in runs:
        scores[run], metrics[run] = math_run(data, run)
    keys = sorted(scores["unedited"])
    check(all(sorted(v) == keys for v in scores.values()), "question ID mismatch")
    arr = np.array([[scores[r][k] for k in keys] for r in runs])
    paired = arr[1:] - arr[0]
    rng = np.random.default_rng(SEED)
    boot = np.concatenate([paired[:, rng.integers(500, size=(500, 500))].mean(axis=-1)
                           for _ in range(40)], axis=1)
    for idx, run in enumerate(runs[1:]):
        d = paired[idx]
        metrics[run].update(
            delta_pp=float(d.mean()*100),
            paired_95_pp=np.percentile(boot[idx]*100, [2.5, 97.5]).tolist(),
            better_tied_worse=[int(np.count_nonzero(a)) for a in [d > 0, d == 0, d < 0]])
    return {"scope": "Published first-order scores, four binary outcomes per problem, "
                     "500 paired problem IDs, 20,000 problem bootstrap resamples. "
                     "Each interval is marginal. No rerun or search variance.", "runs": metrics}


def confirm(data):
    rows = list(csv.DictReader(io.StringIO(data.text(PATH+"work_notes/final_confirmation.csv"))))
    check(len(rows) == len({r["id"] for r in rows}) == 1152, "practice count or duplicates")
    def tally(subset):
        n = len(subset)
        a = np.array([int(r["original"]) for r in subset])
        b = np.array([int(r["edited"]) for r in subset])
        check(np.array_equal(b-a, [int(r["delta"]) for r in subset]), "practice deltas")
        return dict(n=n, base_correct=int(a.sum()), edited_correct=int(b.sum()),
                    gains=int((b>a).sum()), losses=int((a>b).sum()))
    return {"all": tally(rows), "base_cut": tally([r for r in rows if r["original_cut"]=="1"]),
            "base_finished": tally([r for r in rows if r["original_cut"]=="0"]),
            "scope": "Practice split, single draws. Conditioning on observed baseline truncation "
                     "is descriptive and subject to regression to the mean."}


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("repo", type=Path)
    data = Inputs(args.parse_args().repo)
    out = {"repo": "RikiyaT/lm_understand-logs", "revision": REF, "seed": SEED,
           "numpy": np.__version__, "car": car_audit(data), "qwen_patch": qwen_patch(data),
           "qwen_math500": qwen_scores(data), "qwen_practice": confirm(data)}
    out.update(input_files=len(data.hashes), inputs_sha256=data.digest())
    check(data.digest() == DATA_SHA, "input files differ from the audited revision")
    print(json.dumps(out, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
