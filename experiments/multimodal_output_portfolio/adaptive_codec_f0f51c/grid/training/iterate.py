"""Full-panel training with fixed proposals and exact-table acceptance checks."""

import argparse
import json
import os
import time
from pathlib import Path

import certificate
import numpy as np
import torch
from torch.nn.utils import parameters_to_vector

import all_views as v
import check_views

pb = v.pb
w = pb.w
HERE = Path(__file__).resolve().parent
PAIRS = ("HP", "HS", "FP", "RP")
STEPS = 32
SCALE = 10**16
CHECK = HERE / "views_v1.json"


def sources():
    if check_views.code() != json.loads(CHECK.read_text())["source"]:
        raise ValueError("views")
    return {
        p.name: w.rg.sha(p)
        for p in (
            Path(__file__),
            CHECK,
            pb.LOCK,
            pb.PAIRS,
            HERE / "UPDATE_ZH.md",
            Path(certificate.__file__),
            Path(certificate.budget.__file__),
            Path(v.coupled.contracts.__file__),
            Path(v.coupled.pooled.__file__),
            Path(v.coupled.__file__),
            Path(v.__file__),
            Path(v.share.__file__),
        )
    }


@torch.no_grad()
def vector(net):
    return parameters_to_vector(net.parameters()).clone()


@torch.no_grad()
def assign(net, values):
    start = 0
    for p in net.parameters():
        p.copy_(values[start : start + p.numel()].view_as(p))
        start += p.numel()
    if start != len(values):
        raise ValueError("weights")


def summary(p):
    s = p.book.solution
    interval = certificate.limits(
        s.report(), p.book.group.tolist(), p.book.table.tolist()
    )
    values = p.hard.reshape(-1, 2, 4, 4).mean(0)
    if not interval[0] <= interval[1] or interval[1] - interval[0] > 10**7:
        raise ArithmeticError("gap")
    return {
        "loss": p.loss,
        "J": p.book.price,
        "limits": interval,
        "argmax_J": p.hard_price,
        "trees": s.mix().sum(0).tolist(),
        "quality": values.tolist(),
    }


def direction(g, mu, nu, t):
    norm = float(g.norm())
    g = g * min(1.0, 2 / max(norm, 1.0e-30))
    mu.mul_(0.9).add_(g, alpha=0.1)
    nu.mul_(0.99).addcmul_(g, g, value=0.01)
    denom = (nu / (1 - 0.99**t)).sqrt() + 1.0e-8
    d = (mu / (1 - 0.9**t)) / denom
    reset = float(torch.dot(g, d)) <= 0
    if reset:
        d = g / denom
    slope = float(torch.dot(g, d))
    if not (slope >= 0 and torch.isfinite(d).all()):
        raise ArithmeticError("step")
    return d, {"norm": norm, "slope": slope, "reset": reset}


def move(net, frame, data, groups, old, before, coeff, eta, mu, nu, t):
    grad = v.accumulate(net, frame, data, old, coeff)
    base = vector(net)
    d, record = direction(grad, mu, nu, t)
    records = []
    options = [(0.0, 0, old, before)]
    for index, alpha in enumerate((eta, eta / 4), start=1):
        assign(net, base - alpha * d)
        updated = v.appraise(net, frame, data, *groups)
        obj = summary(updated)
        gain = (obj["limits"][0] - before["limits"][1]) / SCALE
        safe = before["loss"] - obj["loss"] + coeff * gain
        threshold = max(1.0e-12, 0.01 * alpha * record["slope"])
        ok = safe >= threshold and (coeff == 0 or gain >= 0)
        check = old.book.certificate(updated.book.moment)
        if (
            updated.book.price + updated.book.solution.gap + 1e-12
            < old.book.price + check["fixed_gain"]
        ):
            raise ArithmeticError("worse than fixed assignment")
        records.append(
            {
                "step": alpha,
                "utility_bound": gain,
                "lower": safe,
                "improvement_required": threshold,
                "eligible": ok,
                "trial": obj,
                "accounting": check,
            }
        )
        if ok:
            options.append((safe, index, updated, obj))
    _, which, panel, stats = max(options, key=lambda x: x[0])
    assign(net, base - (0.0, eta, eta / 4)[which] * d)
    rate = min(1.0e-3, max(1.0e-7, eta * (0.125, 1.25, 0.5)[which]))
    row = {"t": t, "eta": eta, "kept": which, "trials": records, **record}
    return panel, stats, row, rate


def checkpoint(folder, t, net, mu, nu, history):
    path = folder / f"state_{t:02d}.npz"
    if path.exists():
        raise FileExistsError(path)
    tmp = folder / f"candidate_{t:02d}_{os.getpid()}.npz"
    with tmp.open("xb") as f:
        np.savez(
            f,
            weight=vector(net).numpy(),
            mean=mu.numpy(),
            square=nu.numpy(),
            record=np.asarray(w.dump(history)),
        )
        f.flush()
        os.fsync(f.fileno())
    with np.load(tmp, allow_pickle=False) as rec:
        if (
            not np.array_equal(rec["weight"], vector(net).numpy())
            or not np.array_equal(rec["mean"], mu.numpy())
            or not np.array_equal(rec["square"], nu.numpy())
            or rec["record"].item() != w.dump(history)
        ):
            raise ArithmeticError("state storage")
    os.link(tmp, path)
    tmp.unlink()
    print("checkpoint", folder.name, t, w.rg.sha(path), flush=True)


def restore(folder, net, mu, nu, signature, parent):
    files = sorted(folder.glob("state_??.npz"))
    if not files:
        return None
    with np.load(files[-1], allow_pickle=False) as z:
        rec = json.loads(z["record"].item())
        if (
            rec["source"] != signature
            or rec["parent"] != parent
            or rec["name"] != folder.name
            or int(files[-1].stem[-2:]) != len(rec["trajectory"])
        ):
            raise ValueError("incompatible restart")
        assign(net, torch.from_numpy(z["weight"]))
        mu.copy_(torch.from_numpy(z["mean"]))
        nu.copy_(torch.from_numpy(z["square"]))
    if w.stamp(net) != rec["at"]:
        raise ValueError("restored model")
    return rec


def run(cache, seed, arm):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    signature = sources()
    start = time.perf_counter()
    cpu = time.process_time()
    d, b, z = pb.read(cache)
    tag = str(seed) + arm[0]
    net, frame = v.load_model(cache, d, tag)
    parent = w.stamp(net)
    folder = cache / "update1" / (str(seed) + arm)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (folder / "record.json").exists():
        raise FileExistsError("already trained")
    coeff = 128 if arm[-1] == "P" else 0
    mu = torch.zeros_like(vector(net))
    nu = torch.zeros_like(mu)
    rec = restore(folder, net, mu, nu, signature, parent)
    p = v.appraise(net, frame, d, b, z)
    s = summary(p)
    if rec is None:
        source = json.loads(CHECK.read_text())["models"][tag]
        if s["J"] != source["soft_J"] or s["loss"] != source["full_training_sup"]:
            raise ValueError("wrong initial score")
        rec = {
            "name": folder.name,
            "source": signature,
            "parent": parent,
            "coefficient": coeff,
            "initial": s,
            "trajectory": [],
            "eta": 3.0e-4,
            "wall": 0.0,
            "cpu": 0.0,
        }
    elif rec["current"] != s:
        raise ArithmeticError("restart score")
    w0, c0 = rec["wall"], rec["cpu"]
    print("start", folder.name, len(rec["trajectory"]), s["J"], s["loss"], flush=True)
    for step in range(len(rec["trajectory"]) + 1, STEPS + 1):
        p, s, row, rate = move(
            net, frame, d, (b, z), p, s, coeff, rec["eta"], mu, nu, step
        )
        rec["trajectory"].append(row)
        rec.update(
            eta=rate,
            current=s,
            at=w.stamp(net),
            wall=w0 + time.perf_counter() - start,
            cpu=c0 + time.process_time() - cpu,
        )
        print(
            folder.name,
            step,
            row["kept"],
            s["J"],
            s["loss"],
            s["argmax_J"],
            rate,
            round(rec["cpu"], 2),
            flush=True,
        )
        if step % 8 == 0:
            if signature != sources():
                raise ValueError("updated code")
            checkpoint(folder, step, net, mu, nu, rec)
    weights = folder / "model.npz"
    if weights.exists():
        if w.stamp(w.load(weights, arm[0])) != rec["at"]:
            raise ValueError("different model already present")
        rec["weights"] = w.rg.sha(weights)
    else:
        rec["weights"] = w.save(net, weights)
    restored = w.load(weights, arm[0])
    if (
        w.stamp(restored) != rec["at"]
        or summary(v.appraise(restored, frame, d, b, z)) != s
    ):
        raise ArithmeticError("round trip")
    with (folder / "record.json").open("x") as out:
        out.write(w.dump(rec))
    print("finished", folder.name, rec["weights"], flush=True)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("cache", type=Path)
    args.add_argument("seed", type=int, choices=w.SEEDS)
    args.add_argument("arm", choices=PAIRS)
    run(**vars(args.parse_args()))
