"""A full-vocabulary CounterFact test of same-support and additive one-neuron updates."""

import hashlib
import json
import sys
from pathlib import Path

import torch

from vocab_model import Backbone, timer, digest, DIGESTS
from vocab_experiment import gradient, scores
from vocab_math import separate, activate, POS
from vocab_cone import conic
from external_select import parts, load, SHA

ARMS = ["bp", "gelu", "option", "option2", "residual", "strong"]


def atomic(file, payload):
    tmp = file.with_suffix(".temp")
    tmp.write_text(json.dumps(payload, allow_nan=False, separators=(",", ":")) + "\n")
    tmp.replace(file)


def array_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def configuration(arm):
    add = arm in ["residual", "strong"]
    return add, ("option2" if add else arm), 2.0005 if arm == "strong" else 0.2505


def residual(m, x, z):
    v = m.origin
    return z + activate(x @ v[:128] + v[128], "gelu")[:, None] * v[None, 129:]


def solve(m, data, y, arm):
    if arm == "bp":
        v, meta = gradient(m, data, y)
        return v, dict(backward=32, first=meta["loss"][0], last=meta["loss"][-1])
    add, act, goal = configuration(arm)
    x, z, _ = data
    incoming, cert = separate(x)
    u = x[:POS] @ incoming[:-1] + incoming[-1]
    h = activate(u, act)
    r = residual(m, x[:POS], z[:POS]) if add else z[:POS]
    v, report = conic(
        m.head.weight, m.norm.weight, m.norm.bias, y, r, h, m.norm.eps, goal=goal
    )
    meta = dict(
        gap=cert["gap"],
        steps=cert["steps"],
        min_input=cert["training_separation"],
        cuts=report.get("active"),
        rounds=len(report["rounds"]),
        reason=report.get("reason"),
        conservative=report.get("conservative"),
        est=report.get("rounded_margin"),
        backward=0,
    )
    return (None if v is None else torch.cat([incoming, v])), meta


@torch.no_grad()
def replay(m, raw, data, v, arm, clock, kind):
    add, act, goal = configuration(arm)
    x, z, base = data
    if v is None:
        return base, 0.0
    with timer(clock, kind + "_cached"):
        cached = m.cached(x, residual(m, x, z) if add else z, v, act)

    def extra(module, args, out):
        u = args[0] @ v[:128] + v[128]
        return out + activate(u, act, physical=True)[..., None] * v[129:]

    with timer(clock, kind + "_full"):
        if add:
            hook = m.mlp.register_forward_hook(extra)
            try:
                again, _, real = m.run(raw, last_only=True)
            finally:
                hook.remove()
        else:
            again, _, real = m.run(raw, v, act, last_only=True)
    if not torch.equal(x, again):
        raise ValueError("frozen input differs")
    error = float((cached - real).abs().max())
    if not error < 1e-4:
        raise ArithmeticError("failed replay", error)
    return real, error


def measure(l, base, y, t, n):
    item = scores(l, base, y, n)
    item.pop("top")
    item.update(
        pair=(l[:, y] - l[:, t]).tolist(),
        neighborhood_wins=int((l[n:, t] > l[n:, y]).sum()),
    )
    return item


def example(m, case, row, idx, arms=ARMS):
    raw, _, rel, new, old, para, near = parts(case)
    y, t = row["target"], row["old"]
    assert m.encode(new) == [y] and m.encode(old) == [t] and rel == row["relation"]
    dev = (
        [raw]
        + [p + raw for p in m.tasks["train_prefixes"]]
        + m.tasks["dev_preservation"]
    )
    assert len(dev) == 16
    times = {}
    count = m.calls
    with timer(times, "extract"):
        data = m.run(dev, last_only=True)
    assert int(data[2][0].argmax()) == row["top"] != y
    variants = {}
    patches = {}
    start = idx % len(arms)
    for arm in arms[start:] + arms[:start]:
        clock = {}
        with timer(clock, "build"):
            v, meta = solve(m, data, y, arm)
        pred, error = replay(m, dev, data, v, arm, clock, "dev")
        check = scores(pred, data[2], y, POS)
        valid = v is not None and check["target"] and check["preserved"] >= 11
        if (
            v is not None
            and arm != "bp"
            and min(check["margins"]) < configuration(arm)[2] - 0.0005
        ):
            valid = False
            meta["reason"] = "margin"
        base = 0 if configuration(arm)[0] else m.origin
        variants[arm] = dict(
            build=meta,
            clock=clock,
            dev_error=error,
            dev=check,
            accept=valid,
            patch=digest(v) if v is not None else None,
            norm=float((v - base).double().norm()) if v is not None else 0.0,
        )
        patches[arm] = v
    # Test data enters only after all patches and acceptance flags are fixed.
    test = [raw, *para, *near]
    assert len(test) == 13
    with timer(times, "test"):
        frozen = m.run(test, last_only=True)
    for arm, v in patches.items():
        a = variants[arm]
        out, err = replay(m, test, frozen, v, arm, a["clock"], "test")
        a.update(test_error=err, test=measure(out, frozen[2], y, t, 3))
    return dict(
        id=row["id"],
        clock=times,
        calls=m.calls - count,
        original=measure(frozen[2], frozen[2], y, t, 3),
        arms=variants,
    )


def panel(folder, source, dest, selection=Path("external_ids.json")):
    torch.set_num_threads(1)
    torch.manual_seed(621383)
    meta = json.loads(selection.read_text())
    assert meta["sha"] == SHA and meta["model"] == DIGESTS and len(meta["items"]) == 64
    base = dict(
        inputs=DIGESTS,
        selection=array_hash(selection),
        data=SHA,
        arms=ARMS,
        torch=str(torch.__version__),
        source={
            key: array_hash(Path(key + ".py"))
            for key in [
                "external_suite",
                "external_select",
                "vocab_model",
                "vocab_experiment",
                "vocab_math",
                "vocab_cone",
            ]
        },
    )
    panel = (
        json.loads(dest.read_text())
        if dest.exists()
        else {**base, "rows": [], "starts": []}
    )
    if not all(panel[k] == v for k, v in base.items()):
        raise ValueError("input or source changed")
    rows = panel["rows"]
    assert [v["id"] for v in rows] == [v["id"] for v in meta["items"][: len(rows)]]
    clock = {}
    with timer(clock, "startup"):
        m = Backbone(folder)
        data = load(source)
    panel["starts"].append(dict(resume=len(rows), clock=clock))
    for idx in range(len(rows), 64):
        r = meta["items"][idx]
        row = example(m, data[r["id"]], r, idx)
        rows.append(row)
        atomic(dest, panel)
        print(
            idx,
            r["id"],
            row["calls"],
            [int(row["arms"][k]["accept"]) for k in ARMS],
            flush=True,
        )


if __name__ == "__main__":
    panel(*map(Path, sys.argv[1:]))
