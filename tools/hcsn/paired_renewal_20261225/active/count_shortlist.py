"""Pairwise robust decision with independent logit bounds followed by exact refinement."""

from pathlib import Path
import json, sys, tempfile
from hashlib import sha256
from time import process_time, perf_counter
from statistics import median
import torch
from torch.nn import functional as F
from contact_speech import Speech, excess
from count_refine import GUARD, send, transport, receive, features, box
from count_native_src import program
from count_native_check import table
from native_check import build
from relation_results import check, read
from soft_record import decode
from vocab_model import digest


def exact(w, b, cls, x, r):
    results = []
    for i in range(0, len(cls), 64):
        sl = slice(i, i + 64)
        sub = cls[sl]
        diff = w[sub, None] - w
        at = (diff * x[sl, None]).sum(-1) + b[sub, None] - b
        margin = at - (diff.abs() * r[sl, None]).sum(-1)
        results.append(margin > GUARD)
    z = torch.cat(results)
    z.scatter_(1, cls[:, None], True)
    return z


def short(w, b, cls, x, r):
    mean = F.linear(x, w, b)
    rad = F.linear(r, w.abs())
    cheap = (mean - rad).gather(1, cls[:, None]) - (mean + rad)
    z = cheap > GUARD + 1.0e-9
    z.scatter_(1, cls[:, None], True)
    i, j = (~z).nonzero(as_tuple=True)
    if len(i):
        d = w[cls[i]] - w[j]
        m = (d * x[i]).sum(-1) + b[cls[i]] - b[j] - (d.abs() * r[i]).sum(-1)
        z[i, j] = m > GUARD
    return z, len(i)


def fixture():
    w = torch.tensor([[1.0, -1.0], [1.0, -1.0], [-1.0, 1.0], [0.0, 0.0]])
    b = torch.tensor([0.0, -2.0 * GUARD, 0.0, 0.0])
    c = torch.zeros(4, dtype=torch.long)
    x = torch.tensor([[0.0, 0.0], [1.0, -1.0], [0.5, 0.5], [0.5, 0.0]])
    r = torch.tensor([[1.0, 1.0], [0.0, 0.0], [0.0, 0.0], [0.5, 0.0]])
    truth = exact(w, b, c, x, r)
    z, n = short(w, b, c, x, r)
    assert (
        torch.equal(truth, z)
        and z[:, 1].all()
        and z.all(1).tolist() == [False, True, False, False]
    )
    return n


def measure(f, *args):
    cpu, wall = process_time(), perf_counter()
    value = f(*args)
    return value, [process_time() - cpu, perf_counter() - wall]


def prepare(m, center, region):
    cls = m.head(features(m, center, excess(center, 0.0))).argmax(1)
    lo, hi = box(m, *region)
    return cls, (lo + hi) * 0.5, (hi - lo) * 0.5


def evaluate(m, inputs, offset):
    params = (m.head.weight, m.head.bias)
    center, region = inputs
    args = (*params, *prepare(m, center, region))
    control = exact(*args)
    trial, n = short(*args)
    assert torch.equal(control, trial)
    timings = []
    for i in range(5):
        values, d = measure(prepare, m, center, region)
        a = (*params, *values)
        if (offset + i) % 2:
            (flags, num), b = measure(short, *a)
            ref, c = measure(exact, *a)
        else:
            ref, c = measure(exact, *a)
            (flags, num), b = measure(short, *a)
        assert torch.equal(flags, ref) and torch.equal(ref, control) and num == n
        timings.append([*d, *c, *b])
    return control.all(1), dict(
        checks=len(center) * 19, remaining=n, flags=digest(control), times=timings
    )


@torch.no_grad()
def compare(code, t, folder, record, index):
    seed = record["seed"]
    packet = torch.load(
        folder / f"grid_{seed}.pt", weights_only=True, map_location="cpu"
    )
    assert {k: digest(v) for k, v in packet["weights"].items()} == read(
        f"crossing_{seed}_cold.json"
    )["row"]["weights"]
    with torch.enable_grad():
        m = Speech("cold")
    m.load_state_dict(packet["weights"])
    tables = {}
    h = packet["h"]
    for j, key in enumerate(["nearest", "rest"]):
        mode = key == "rest"
        panel = record["arms"][key]
        steps = torch.from_numpy(decode(panel["steps"]).copy())
        alive = torch.arange(len(h))
        state = None
        work = []
        for i, expected in enumerate(panel["rounds"]):
            ids = send(h[alive], state, mode)
            values, p = transport(*code, t, ids)
            assert sha256(p.tobytes()).hexdigest() == expected["wire"]
            x, region = receive(values, state, mode)
            ok, detail = evaluate(m, (x, region), index + j + i)
            assert torch.equal(steps[alive] == i, ok)
            state = tuple(z[~ok] for z in region)
            alive = alive[~ok]
            work.append(detail)
        assert len(alive) == 0
        tables[key] = work
    return dict(seed=seed, arms=tables)


def summary(rows):
    panels = {}
    for key in ("nearest", "rest"):
        batches = [v for r in rows for v in r["arms"][key]]
        times = [
            sum(median(d[k] for d in c["times"]) for c in batches) for k in range(6)
        ]
        panels[key] = dict(
            total=sum(q["checks"] for q in batches),
            remaining=sum(q["remaining"] for q in batches),
            seconds=times,
            cpu=times[2] / times[4],
            with_features=(times[0] + times[2]) / (times[0] + times[4]),
            wall_with_features=(times[1] + times[3]) / (times[1] + times[5]),
        )
    return panels


def main(assembler, folder):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    prior = read("count_native_check.json")
    plan = read("count_refine_check.json")
    check(prior["source"])
    check(plan["source"])
    f = fixture()
    t = table()
    with tempfile.TemporaryDirectory() as tmp:
        code = []
        for i, name in enumerate(["fire_send", "fire_read"]):
            out = Path(tmp) / name
            out.mkdir()
            native, info = build(
                assembler, out, name + ".hepta", lambda: program(i), name
            )
            assert info["object_sha256"] == prior["programs"][name]["object_sha256"]
            code.append(native)
        rows = [compare(code, t, folder, r, j) for j, r in enumerate(plan["records"])]
    return dict(
        source={
            p: sha256(Path(p).read_bytes()).hexdigest()
            for p in [
                "PAIR_PRUNE_PLAN.md",
                "count_shortlist.py",
                "count_refine_check.json",
                "count_refine.py",
            ]
        },
        fixture_remaining=f,
        fields="feature_cpu feature_wall exact_cpu exact_wall short_cpu short_wall".split(),
        summary=summary(rows),
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            main(*map(Path, sys.argv[1:3])), separators=(",", ":"), allow_nan=False
        )
    )
