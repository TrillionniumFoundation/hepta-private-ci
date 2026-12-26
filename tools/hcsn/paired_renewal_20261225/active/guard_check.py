"""Independently bound cold onset features and scores. HIA gets decoded IDs only."""

from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json, sys, tempfile
import torch
import numpy as np
from count_refine import GUARD, send, transport, features
from contact_speech import Speech, excess
from guard_src import Q, N, OFF, LENGTH, WIDTH, MAX_ROWS, CLASSES, EXTRA, bounds, scores
from count_native_check import table
from count_native_src import program
from relation_results import read, check
from soft_record import encode, decode
from packed_check import invoke
from native_check import build
from vocab_model import digest, timer

PIN = "6dc31ebff7360fcb61efdaa02e5b77d25b38324869275a994d133b8a4bd213dd"
SEEDS = (431, 773, 991)
MODULES = {
    "fire_box": bounds,
    "fire_scores": scores,
    "fire_send": lambda: program(False),
    "fire_read": lambda: program(True),
}


def fingerprint(x):
    return sha256(x.tobytes()).hexdigest()


def constants():
    packet = read("guard_table.json")
    check(packet["source"])
    grid = np.array(packet["table"], dtype="<i8")
    assert grid.shape == (LENGTH,) and fingerprint(grid) == packet["digest"] == PIN
    return grid


def weights(m):
    vals = []
    worst = 0
    for bias, row in zip(m.head.bias.tolist(), m.head.weight.tolist(), strict=True):
        exact = [6 * Fraction.from_float(v) for v in row]
        shift = Fraction.from_float(bias) - sum(
            x * Fraction.from_float((m.r0, m.r1)[j % 2]) for j, x in enumerate(exact)
        )
        offset = round(shift * Q**2)
        coeff = [round(x * Q) for x in exact]
        bound = (
            abs(offset)
            + EXTRA
            + sum(abs(x) * Q * (1 + j % 2) for j, x in enumerate(coeff))
        )
        worst = max(worst, bound)
        assert worst < 2**63
        vals.append([offset] + coeff)
    return np.array(vals, dtype="<i8"), worst


def integer_box(x, t):
    a = x.reshape(-1, 16).astype("<i8")
    assert a.min() >= 0 and a.max() <= N
    l, r, h1, h2 = t[:OFF].reshape(-1, 4)[a].transpose(2, 0, 1)
    z = t[OFF:]

    def side(cur, old):
        history = np.pad(old, ((0, 0), (2, 0)))
        q = history[:, 1:-1]
        p = history[:, :-2] + q
        return z[cur] + (z[cur + q] - z[q]) + (z[cur + p] - z[p])

    lo = np.maximum(side(l, r) - 4, 0)
    hi = np.where(a == 0, 0, side(r, l) + 4)
    return np.stack([h1, h2, lo, hi], -1).reshape(-1, WIDTH, 4)


def integer_scores(box, mat):
    assert box.shape[1:] == (WIDTH, 4)
    a, b = box.reshape(len(box), WIDTH * 2, 2).transpose(2, 0, 1)
    w = mat[:, 1:]
    p = np.maximum(w, 0)
    n = np.minimum(w, 0)
    return np.stack(
        [mat[:, 0] - EXTRA + a @ p.T + b @ n.T, mat[:, 0] + EXTRA + b @ p.T + a @ n.T],
        2,
    )


def execute(f, x, params, y):
    for i in range(0, len(x), MAX_ROWS):
        sl = slice(i, i + MAX_ROWS)
        if invoke(f, x[sl], params, y[sl]) != 0:
            raise ArithmeticError("refused valid call")


def decide(interval):
    # Differences can exceed signed int64. Shift the rival score only.
    lo, hi = interval.transpose(2, 0, 1)
    idx = np.arange(len(interval))
    label = lo.argmax(1)
    rival = hi.copy()
    rival[idx, label] = np.iinfo(np.int64).min
    best = rival.max(1)
    gap = int(np.ceil(GUARD * Q**2))
    assert int(best.max()) + gap < 2**63
    ok = lo[idx, label] > best + gap
    return np.where(ok, label, 255).astype("u1")


def invalid(g, h, x, t, z, m, w):
    n = 0
    for f, a, b, c in ((g, x, t, z), (h, z, m, w)):
        for d in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]:
            assert invoke(f, a, b, c, d) == 255
            n += 1
    for j in (0, 15, 16, x.size - 1):
        bad = x.copy()
        bad.flat[j] = 1024
        assert invoke(g, bad, t, z.copy()) == 255
        n += 1
    for j, v in [(0, -1), (0, Q + 1), (1, Q + 1), (2, -1), (3, 2 * Q + 1)]:
        bad = z.copy()
        bad.reshape(-1, 4)[-1, j] = v
        assert invoke(h, bad, m, w.copy()) == 255
        n += 1
    return n


@torch.no_grad()
def run_one(func, grid, wire, folder, prev):
    seed = prev["seed"]
    old = read(f"crossing_{seed}_cold.json")
    check(old["fixed"]["sources"])
    packet = torch.load(
        folder / f"grid_{seed}.pt", weights_only=True, map_location="cpu"
    )
    assert {k: digest(v) for k, v in packet["weights"].items()} == old["row"]["weights"]
    with torch.enable_grad():
        m = Speech("cold")
    m.load_state_dict(packet["weights"])
    h = packet["h"]
    assert h.shape == (2264, 12, 16) and torch.all((h >= 0) & (h <= 1))
    mat, risk = weights(m)
    clock = {}
    with timer(clock, "wire"):
        ids, p = transport(
            func["fire_send"], func["fire_read"], wire, send(h, None, True)
        )
        x = ids.numpy().astype("<u2", order="C").reshape(-1, WIDTH)
    prior = prev["arms"]["rest"]
    assert fingerprint(p) == prior["rounds"][0]["wire"]
    g, f = func["fire_box"], func["fire_scores"]
    z = np.empty((*x.shape, 4), dtype="<i8")
    w = np.empty((len(x), CLASSES, 2), dtype="<i8")
    with timer(clock, "features"):
        execute(g, x, grid, z)
    with timer(clock, "scores"):
        execute(f, z, mat, w)
    with timer(clock, "host"):
        pred = decide(w)
    assert np.array_equal(z, integer_box(x, grid)) and np.array_equal(
        w, integer_scores(z, mat)
    )
    E = excess(h, 0.0)
    raw = torch.stack((h, E), -1).flatten(1).numpy()
    logits = m.head(features(m, h, E)).numpy()
    winner = logits.argmax(1)
    assert np.array_equal(winner, packet["pred"].numpy()) and np.array_equal(
        winner, decode(old["row"]["test"]["prediction"])
    )

    def validate(u, v, scale):
        low, high = v.reshape(*u.shape, 2).transpose(2, 0, 1) / scale
        assert np.all((low <= u) & (u <= high))
        return dict(
            checked=u.size,
            lo=float((u - low).min()),
            hi=float((high - u).min()),
            mean_width=float((high - low).mean()),
            max_width=float((high - low).max()),
        )

    stats = [validate(raw, z, Q), validate(logits, w, Q**2)]
    ok = pred != 255
    prior_ok = decode(prior["steps"]) == 0
    assert (
        prior_ok.shape == ok.shape
        and int(prior_ok.sum()) == prior["rounds"][0]["accepted"]
    )
    assert np.array_equal(winner[ok], pred[ok])
    return dict(
        seed=seed,
        wire=fingerprint(p),
        model=fingerprint(mat),
        accumulator=risk,
        boxes=fingerprint(z),
        scores=fingerprint(w),
        range_checks=stats,
        clock=clock,
        model_bytes=mat.nbytes,
        buffers=[a[:MAX_ROWS].nbytes for a in [x, z, w]],
        refused=invalid(g, f, x[:2], grid, z[:2], mat, w[:2]),
        accepted=int(ok.sum()),
        deferred=int((~ok).sum()),
        pairwise=int(prior_ok.sum()),
        only_pairwise=int((~ok & prior_ok).sum()),
        only_native=int((ok & ~prior_ok).sum()),
        false_accept=int((ok & (winner != pred)).sum()),
        answer=encode(pred),
    )


def compile_all(assembler, tmp, programs=MODULES):
    funcs = {}
    meta = {}
    for name, source in programs.items():
        out = Path(tmp) / name
        out.mkdir()
        funcs[name], meta[name] = build(assembler, out, name + ".hepta", source, name)
    return funcs, meta


def run(assembler, folder):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    prior = read("count_refine_check.json")
    check(prior["source"])
    grid = constants()
    wire = table()
    assert tuple(a["seed"] for a in prior["records"]) == SEEDS
    with tempfile.TemporaryDirectory() as tmp:
        func, meta = compile_all(assembler, tmp)
        rows = [run_one(func, grid, wire, folder, a) for a in prior["records"]]
    code = [
        "guard_table.json",
        "guard_src.py",
        "guard_check.py",
        "count_native_check.py",
        "count_refine.py",
        "count_refine_check.json",
        "INTEGER_GUARD_PLAN.md",
        *[s + ".hepta" for s in MODULES],
    ]
    return dict(
        source={p: sha256(Path(p).read_bytes()).hexdigest() for p in code},
        programs=meta,
        table_bytes=grid.nbytes,
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(*map(Path, sys.argv[1:3])), separators=(",", ":"), allow_nan=False
        )
    )
