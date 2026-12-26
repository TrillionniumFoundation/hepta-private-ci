"""Reopen the frozen checkpoints in a new process and replay actual deliveries.

Only the outer harness has the full media and targets. The service sees one
initial request, a metered callback, and the fitted policy and content heads.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

import av
import numpy as np
import torch
from control import T
from delivery import Broker, Request, Static, decode, serve
from evaluate import inventory, load_model, read_seal, sha, sources
from media import (
    SCRIPTS,
    Outputs,
    evaluate_panel,
    load,
    observe,
    roster,
    scores,
    subset,
    train_expert,
)
from metrics import summarize
from regression import baseline
from train_data import read

SEED = 71


class Network:
    def __init__(self, model):
        self.model = model

    def begin(self, visible):
        logits, carry = self.model.begin(torch.as_tensor(visible, dtype=T))
        return int(logits.argmax(1).item()), carry

    def resume(self, carry, first, visible):
        logits = self.model.resume(
            carry, torch.tensor([first]), torch.as_tensor(visible, dtype=T)
        )
        return bool(logits.argmax(1).item())


def requests(raw):
    n = len(raw["actor"])
    for letter in (False, True):
        for i in range(n):
            cue = SCRIPTS[int(raw["script"][i])][0] if letter else 0
            wave = raw["wav"][i]
            frames = raw["frames"][i]
            request = Request(wave[:12].copy(), frames[:12].copy(), cue)
            yield i, letter, Broker(request, wave[12:16].copy(), frames[12:16].copy())


def totals(durations):
    t = 1000 * np.asarray(durations)
    return {
        "mean_ms": float(t.mean()),
        "median_ms": float(np.median(t)),
        "p95_ms": float(np.quantile(t, 0.95)),
        "sum_s": float(t.sum() / 1000),
    }


def replay(policy, experts, raw, reference, expected_paths, q):
    # Hash encoded bytes in memory. Do not publish samples or per-person traces.
    counters = np.zeros(4, dtype=np.int64)
    digest = hashlib.sha256()
    times = []
    chosen = []
    actual = []
    for j, (i, letter, broker) in enumerate(requests(raw)):
        route, pack, elapsed = serve(broker.request, broker.read, policy, experts)
        broker.verify(route)
        if route != expected_paths[j]:
            raise AssertionError("offline route differs")
        t0 = time.perf_counter()
        sentence, still, pcm, movie = decode(pack)
        t1 = time.perf_counter()
        expected = reference[int(letter)][broker.mask]
        for r, value in enumerate((sentence, still, pcm, movie)):
            gold = getattr(expected, ("script", "image", "audio", "video")[r])[
                i : i + 1
            ]
            if not np.array_equal(value, gold):
                raise AssertionError("decoded content differs from offline forecast")
            counters[r] += len(pack[r])
            digest.update(len(pack[r]).to_bytes(8, "little"))
            digest.update(pack[r])
        obs = Outputs(sentence, pcm, movie, still, np.empty(0), np.empty(0))
        quality = scores(obs, subset(raw, slice(i, i + 1)))[0]
        err = np.abs(quality - q[j, broker.mask]).max()
        if not err <= 1e-12:
            raise AssertionError("quality differs")
        actual.append(quality)
        chosen.append(route)
        times.append([*elapsed, t1 - t0, time.perf_counter() - t1])
    chosen = np.asarray(chosen)
    row, _ = summarize(q, chosen, len(np.unique(raw["actor"])))
    if not np.allclose(np.mean(actual, axis=0), row["quality"], atol=1e-12, rtol=0):
        raise AssertionError("aggregate quality differs")
    times = np.array(times)
    return {
        "decision_experts": totals(times[:, 0]),
        "encoding": totals(times[:, 1]),
        "decode": totals(times[:, 2]),
        "evaluation_and_checks": totals(times[:, 3]),
        "service": totals(times[:, :2].sum(1)),
        "service_and_decode": totals(times[:, :3].sum(1)),
        "payload_bytes": counters.tolist(),
        "deliveries": len(chosen),
        "verified_files": len(chosen) * 4,
        "payload_sha256": digest.hexdigest(),
        "result": row,
    }


@torch.no_grad()
def validate(root, stage, seal):
    torch.set_num_threads(1)
    start = time.perf_counter()
    bank = root / "rav"
    fits = root / "fits"
    records = inventory(fits)
    identity = seal["identity"]
    if (
        seal["stage"] != "tune"
        or identity["source"] != sources()
        or sha(root / "train1.npz") != identity["training"]
        or {k: v["checkpoint_sha256"] for k, v in records.items()}
        != identity["weights"]
    ):
        raise ValueError("seal mismatch")
    test = range(13, 17) if stage == "tune" else range(17, 25)
    roster(bank, range(1, test.stop))
    tr = load(bank, range(1, 13))
    experts = [train_expert(tr, k) for k in range(4)]
    x, q, extra, _ = read(root / "train1.npz")
    cases = load(bank, test)
    tx, tq = evaluate_panel(experts, cases)
    reference = [
        [experts[i].predict(observe(cases, i, disclose)) for i in range(4)]
        for disclose in (False, True)
    ]
    out = {
        "stage": stage,
        "seed": SEED,
        "torch": str(torch.__version__),
        "numpy": str(np.__version__),
        "pyav": str(av.__version__),
        "threads": 1,
        "raw_recordings": len(cases["actor"]),
        "runs": {},
        "load_and_reference_s": time.perf_counter() - start,
    }
    for name in (
        "train_static",
        "root_ridge",
        "feedback_ridge",
        "direct",
        "direct_plain",
        "qvi",
        "open",
    ):
        if name == "train_static":
            policy = Static(seal["constant"])
            expected = np.full(len(tx), seal["constant"], dtype=int)
        elif name.endswith("_ridge"):
            policy = baseline(
                x, q, extra, 4, seal["penalties"][name], name == "feedback_ridge"
            )
            expected = policy.routes(tx)
        else:
            model = load_model(fits, records, name, SEED)
            policy = Network(model)
            expected = torch.cat(
                [model.greedy(a) for a in torch.as_tensor(tx, dtype=T).split(96)]
            ).numpy()
        row = replay(policy, experts, cases, reference, expected, tq)
        out["runs"][name] = row
        print(
            name,
            row["deliveries"],
            row["result"]["ce"],
            row["service"]["median_ms"],
            flush=True,
        )
    out["wall_s"] = time.perf_counter() - start
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("stage", choices=("tune", "held"))
    p.add_argument("seal", type=Path)
    p.add_argument("digest")
    p.add_argument("result", type=Path)
    args = p.parse_args()
    if args.result.exists():
        raise ValueError("result exists")
    report = validate(args.root, args.stage, read_seal(args.seal, args.digest))
    report["seal_sha256"] = args.digest
    with args.result.open("x") as stream:
        print(json.dumps(report, indent=2, allow_nan=False), file=stream)
