"""Check the real HCSN state, decoded content and HIA actions on paid event streams."""

import argparse
import hashlib
import json
import struct
import subprocess
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import torch
from delivery import append, decode, encode
from hia_order import Order
from media import Observation, Outputs, features, load, scores, subset
from qvi_torch import flat

from joint import FEES, T
from learn import SEEDS, restore, sha
from panel import GROUPS, normalize, render, visible
from revision import Revision
from score import ce, features_from_fit, quality, scoring_target

KEYS = ("script", "image", "audio", "video")


def wire(model, n):
    names = (
        "encoder.0",
        "encoder.2",
        "encoder.3",
        "drive",
        "root",
        "child",
        "predict.0",
        "text",
        "acoustic",
        "visual",
    )
    keys = [name + "." + part for name in names for part in ("weight", "bias")] + [
        "physical.p",
        "physical.adapter",
    ]
    state = dict(model.named_parameters())
    if sorted(keys) != sorted(state):
        raise ValueError("parameter inventory")
    w = torch.cat([state[k].detach().reshape(-1) for k in keys])
    if w.numel() != 61660 or not torch.isfinite(w).all():
        raise ValueError("wrong weight shape")
    return b"NDUJ0001" + struct.pack("<I", n) + w.numpy().astype("<f8").tobytes()


def send(proc, vector, grant):
    if grant:
        proc.stdin.write(bytes([grant]))
    proc.stdin.write(vector.astype("<f8").tobytes())
    proc.stdin.flush()
    n = 5 if grant else 3
    reply = np.frombuffer(proc.stdout.read(8 * (n + 786)), dtype="<f8")
    if (
        len(reply) != n + 786
        or not np.isfinite(reply).all()
        or int(reply[:n].argmax()) != reply[n]
    ):
        raise ValueError("invalid native reply")
    return reply


def from_words(obs, letter, words):
    if words.shape != (385,):
        raise ValueError("heads")
    return render(
        obs,
        obs.mask,
        np.array([letter]),
        words[:1],
        words[1:65].reshape(1, 4, 16),
        words[65:].reshape(1, 5, 8, 8),
    )


def combine(old, new, k):
    if type(k) is not int or k not in range(5):
        raise ValueError("revision")
    if not k:
        return old
    key = KEYS[k - 1]
    return replace(old, **{key: getattr(new, key)})


def vector(obs, mean, sd, letter):
    z = normalize(features(obs)[0], mean[obs.mask], sd[obs.mask])
    return np.r_[z, float(letter)]


def deliver(proc, order, revise, stats, obs, letter, get):
    # No withheld array or truth is passed to the policy. get() is a one-shot broker.
    first = send(proc, vector(obs, *stats, letter), 0)
    base = from_words(obs, letter, first[4:389])
    grant, _ = order.decide(first[:3].tolist(), 0, 3)
    if grant != first[3]:
        raise ValueError("HIA root divergence")
    if grant == 0:
        return 0, encode(base), first, None
    more = append(obs, grant, get(grant))
    after = send(proc, vector(more, *stats, letter), grant)
    k = revise.decide(after[:5].tolist(), grant, 5 - 2 * grant)
    if k != after[5]:
        raise ValueError("HIA branch divergence")
    extra = from_words(more, letter, after[6:391])
    route = 1 + 5 * (grant - 1) + k
    return route, encode(combine(base, extra, k)), first, after


def request(row, letter):
    wav = row["wav"][:, :16].copy()
    pic = row["frames"][:, :16].copy()
    return Observation(wav, pic, pic[:, 15].copy(), np.zeros(1, dtype=int), 0), letter


class Account:
    def __init__(self, row):
        self.grant = 0
        self.balance = 5
        self.withheld = (row["wav"][0, 16:20], row["frames"][0, 16:20])

    def read(self, grant):
        if type(grant) is not int or grant not in (1, 2) or self.grant:
            raise ValueError("query denied")
        self.grant = grant
        self.balance -= 2 * grant
        return self.withheld[grant - 1].copy()

    def settle(self, route):
        if type(route) is not int or route not in range(11) or self.balance < 1:
            raise ValueError("invalid route")
        grant = 0 if not route else (route - 1) // 5 + 1
        change = route > 0 and (route - 1) % 5 != 0
        self.balance -= int(change)
        if self.grant != grant or 5 - self.balance != 128 * FEES[route]:
            raise ValueError("mismatched charge")
        self.balance = -1
        self.grant = -1


def reference_words(logits, content, state):
    return torch.cat(
        [
            logits,
            logits.argmax(1, keepdim=True).to(T),
            *(q.reshape(len(logits), -1) for q in content),
            flat(state),
        ],
        1,
    ).numpy()


@torch.no_grad()
def reference(model, x):
    # Independent offline evaluator. The child is only advanced on the selected grant.
    result = []
    for block in torch.as_tensor(x, dtype=T).split(96):
        logits, carry, pred = model.begin(block[:, 0])
        first = reference_words(logits, pred, carry[0])
        grant = logits.argmax(1)
        take = grant.nonzero().flatten()
        second = {}
        if len(take):
            g = grant[take]
            xg = block[take, g]
            st = tuple(v[take] for v in carry[0])
            later, pred = model.resume((st, carry[1][take]), g, xg)
            state = model.physical.advance(st, model.encode(xg, g)[1], 4)
            second = dict(
                zip(take.tolist(), reference_words(later, pred, state), strict=True)
            )
        result.extend((a, second.get(k)) for k, a in enumerate(first))
    return result


def audit_numbers(actual, expected, n, err):
    if expected is None or expected[n] != actual[n]:
        raise ValueError("action disagreement")
    groups = {
        "logits": slice(n),
        "scores": slice(n + 1, n + 386),
        "state": slice(n + 386, None),
    }
    for key, sl in groups.items():
        error = float(np.abs(actual[sl] - expected[sl]).max())
        if not np.isfinite(error) or error > 2e-10:
            raise ValueError(f"large {key} delta {error}")
        err[key] = max(error, err.get(key, 0.0))


def one_check(received, truth, row, letter, err):
    route, packet, first, second = received
    a, b = truth
    audit_numbers(first, a, 3, err)
    pred = from_words(visible(row, 0), letter, a[4:389])
    if (b is None) != (second is None):
        raise ValueError("wrong depth")
    if second is not None:
        audit_numbers(second, b, 5, err)
        grant = int(a[3])
        pred = combine(
            pred, from_words(visible(row, grant), letter, b[6:391]), int(b[5])
        )
        if route != 1 + 5 * (grant - 1) + int(b[5]):
            raise ValueError("wrong continuation")
    if packet != encode(pred):
        raise ValueError("payload differs")
    script, image, audio, video = decode(packet)
    out = Outputs(script, audio, video, image, np.empty(0), np.empty(0))
    if any(not np.array_equal(getattr(out, key), getattr(pred, key)) for key in KEYS):
        raise ValueError("codec mismatch")
    return scores(out, scoring_target(row))[0]


def evaluate(bank, binpath, model, order, revise, panel):
    n = len(bank["script"]) * 2
    err = {}
    routes = []
    values = []
    deliveries = hashlib.sha256()
    x = features_from_fit(bank, panel)
    with np.load(panel, allow_pickle=False) as z:
        stats = z["mean"], z["sd"]
    ref = reference(model, x)
    times = []
    with subprocess.Popen(
        [binpath], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(wire(model, n))
        for j, (r, c) in enumerate(ref):
            k = j % (n // 2)
            row = subset(bank, slice(k, k + 1))
            letter = 0 if j < n // 2 else int(row["script"][0]) * 2 - 1
            broker = Account(row)
            obs, cue = request(row, letter)
            t = time.perf_counter_ns()
            received = deliver(proc, order, revise, stats, obs, cue, broker.read)
            broker.settle(received[0])
            times.append(time.perf_counter_ns() - t)
            for payload in received[1]:
                deliveries.update(struct.pack("<Q", len(payload)))
                deliveries.update(payload)
            routes.append(received[0])
            values.append(one_check(received, (r, c), row, letter, err))
        proc.stdin.close()
        if proc.stdout.read() or proc.wait(timeout=15):
            raise ValueError("trailing response or exit status")
    paid = np.count_nonzero(routes)
    reward = quality(np.asarray(values)) - np.asarray(FEES)[routes]
    return {
        "n": n,
        "charged": int(paid),
        "counts": np.bincount(routes, minlength=11).tolist(),
        "hia_calls": int(n + paid),
        "state_coordinates": int((n + paid) * 400),
        "max_abs": err,
        "compared_and_decoded": 4 * n,
        "framed_sha256": deliveries.hexdigest(),
        "ce": ce(reward),
        "mean": np.mean(values, 0).tolist(),
        "wall_ns_p50_p95_p99": np.percentile(times, [50, 95, 99]).tolist(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.report.exists():
        raise ValueError("existing report")
    torch.set_num_threads(1)
    root = args.root
    binpath = root / "joint-forward"
    digest = lambda name: json.loads((root / (name + "-v1.json")).read_bytes())[
        "shared_sha256"
    ]
    order = Order(root / "order-v1.so", digest("order"))
    revise = Revision(root / "revision-v1.so", digest("revision"))
    raw = load(root / "rav", [1] if args.smoke else GROUPS["diagnostic"])
    panel = root / "content_panel.npz"
    result = {
        "smoke": args.smoke,
        "rust": sha(binpath),
        "panel": sha(panel),
        "order": digest("order"),
        "revision": digest("revision"),
        "results": {},
    }
    for seed in SEEDS[:1] if args.smoke else SEEDS:
        key = f"qvi-{seed}"
        path = root / "content_fits" / key
        rec = json.loads(path.with_suffix(".json").read_bytes())
        if (rec["arm"], rec["seed"], rec["panel"]) != ("qvi", seed, result["panel"]):
            raise ValueError("unmatched manifest")
        net = restore(path.with_suffix(".pt"), "qvi", seed, rec["weight"])
        res = evaluate(raw, binpath, net, order, revise, panel)
        if not args.smoke:
            recorded = json.loads((root / "score_content_v1.json").read_bytes())
            expected = recorded["diagnostic"][key]["chosen"]
            if (
                recorded["fits"][key] != rec
                or res["counts"] != expected["counts"]
                or abs(res["ce"] - expected["ce"]) > 1e-14
            ):
                raise ValueError("offline evaluation mismatch")
        res["weights"] = rec["weight"]
        print(key, res, flush=True)
        result["results"][key] = res
    with args.report.open("x") as f:
        print(json.dumps(result, indent=2, allow_nan=False), file=f)
