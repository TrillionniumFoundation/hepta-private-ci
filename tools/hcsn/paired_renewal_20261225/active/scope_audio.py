"""Measure a continuous feed-forward region for an edit without a speaker-ID oracle."""

import json
from time import perf_counter as now
from pathlib import Path
import sys

import torch
from torch.nn.functional import normalize
from guarded_write import Guard, basis
from price_targets import equal, prepare, digest


def ramp(x):
    t = x.clamp(0.0, 1.0)
    return t * t * (3 - 2 * t)


def scores(a, b):
    return int((a.argmax(1) == b).sum())


def sample(g, z, tag):
    pred = equal(z)
    return dict(
        n=len(g),
        correct=scores(pred, tag),
        active=int((g > 1e-9).sum()),
        full=int((g >= 1 - 1.0e-9).sum()),
        mean=float(g.mean()),
    )


def runs(keys, rows, w):
    direction = normalize(keys.mean(0), dim=0)
    centers = [t @ direction for t in rows]
    unit = [torch.ones_like(v) for v in centers]
    yield "every", unit
    # The last entry is solely the frozen old training rows.
    for name, values in [
        ("similar", centers),
        (
            "uncertain",
            [
                -(v[:, 0] - v[:, 1])
                for v in [equal(t @ w).topk(2, dim=1).values for t in rows]
            ],
        ),
    ]:
        for j in (90, 99, 100):
            origin = torch.quantile(values[-1], j / 100)
            yield name + str(j), [ramp((v - origin) / 0.05) for v in values]


@torch.no_grad()
def run(cache):
    torch.set_num_threads(1)
    w = cache["w0"]
    hold = cache["prior"]
    ref = json.loads(Path("price_write.json").read_text())
    assert (
        ref["setup"]["sha"] == cache["setup"]["sha"]
        and ref["setup"]["old"] == cache["setup"]["old"]
    )
    columns = basis(hold)
    data = cache["features"]
    lo, hi = cache["coded"]["physical16"]
    output = []
    start = now()
    offset = 0
    for ix, row in enumerate(cache["rows"]):
        key = row["k"]
        s, q = row["support_idx"], row["query_idx"]
        prev = ref["records"][ix]
        assert prev["support"] == digest(s) == row["support"]
        x, y = data[key]
        unrelated = [v for k, v in data.items() if (k == 11) != (key == 11)]
        sizes = [len(v[0]) for v in unrelated]
        older, labels = [torch.cat([t[i] for t in unrelated]) for i in range(2)]
        inputs = x[s], x[q], older, hold
        predictions = tuple(t @ w for t in inputs)
        pick = slice(offset, offset + len(s))
        low = lo[pick] - predictions[0]
        high = hi[pick] - predictions[0]
        offset += len(s)
        obs = dict(
            k=key,
            seed=row["seed"],
            shots=row["shots"],
            old=scores(equal(predictions[2]), labels),
            query=scores(equal(predictions[1]), y[q]),
            old_person=[
                scores(equal(a), b)
                for a, b in zip(
                    predictions[2].split(sizes), labels.split(sizes), strict=True
                )
            ],
            arms={},
        )
        assert obs["old"] == prev["older"] and obs["query"] == prev["query"]
        route = now()
        for name, gate in runs(inputs[0], inputs, w):
            switch = now() - route
            for n, protect in [(0, columns[:, :0]), (160, columns)]:
                clock = now()
                solver = Guard(inputs[0] * gate[0][:, None], protect)
                d, target, steps, gap, skipped = solver.protected(low, high)
                sec = now() - clock
                credit = solver.evaluate(
                    d, low, high, target, cache["target"][pick] - predictions[0]
                )
                assert credit["worst"] >= -1.0e-9 and credit["gap"] < 1.0e-7
                at = now()
                z = [
                    a + t[:, None] * (v @ d)
                    for t, v, a in zip(gate, inputs, predictions, strict=True)
                ]
                dt = now() - at
                err = float((z[3] - predictions[3]).abs().max())
                if n or name.endswith("100"):
                    assert err < 1.0e-10
                a = sample(gate[1], z[1], y[q])
                b = sample(gate[2], z[2], labels)
                sep = [
                    sample(u, r, v)
                    for u, r, v in zip(
                        gate[2].split(sizes),
                        z[2].split(sizes),
                        labels.split(sizes),
                        strict=True,
                    )
                ]
                if name == "every":
                    assert [a["correct"], b["correct"]] == [
                        prev["trials"][str(n)]["physical16_safe"][k]
                        for k in ("query", "older")
                    ]
                obs["arms"][name + ("_protected" if n else "")] = dict(
                    gate_seconds=switch,
                    training=sec,
                    apply=dt,
                    support=float(gate[0].mean()),
                    query=a,
                    old=b,
                    old_person=sep,
                    anchor=err,
                    iterations=steps,
                    skip=skipped,
                    guarantee=credit["worst"],
                    actual=credit["actual"],
                    gap=credit["gap"],
                )
            route = now()
        print(
            ix,
            key,
            row["shots"],
            obs["query"],
            [a["query"]["correct"] for a in obs["arms"].values()],
            flush=True,
        )
        output.append(obs)
    return dict(records=output, seconds=now() - start, keys=ref["setup"]["sha"])


if __name__ == "__main__":
    path = Path(sys.argv[1])
    data = (
        prepare(path)
        if path.suffix == ".npz"
        else torch.load(path, map_location="cpu", weights_only=True)
    )
    Path("scope_audio.json").write_text(
        json.dumps(run(data), separators=(",", ":"), allow_nan=False) + "\n"
    )
