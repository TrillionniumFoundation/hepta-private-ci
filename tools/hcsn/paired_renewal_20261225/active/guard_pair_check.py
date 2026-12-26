"""Cluster only those comparisons that cannot be ruled out by disjoint scoring."""

from pathlib import Path
from hashlib import sha256
import sys, tempfile, json
import torch
import numpy as np
from guard_check import constants, weights, compile_all, decide, execute, fingerprint
from guard_src import Q, WIDTH, EXTRA, CLASSES, MAX_ROWS, bounds, scores
from guard_pair_src import render, WORDS
from count_refine import GUARD, send
from contact_speech import Speech
from soft_record import encode, decode
from relation_results import read, check
from packed_check import invoke
from vocab_model import timer, digest

GAP = int(np.ceil(GUARD * Q**2))


def shortlist(box, score):
    lo, hi = score.transpose(2, 0, 1)
    idx = np.arange(len(lo))
    # Assertions on row absolute sums in evaluate() cover score sums as well.
    cand = (lo + hi).argmax(axis=1)
    cheap = lo[idx, cand, None] - hi > GAP
    cheap[idx, cand] = True
    i, j = np.where(~cheap)
    buf = np.empty((len(i), WORDS), dtype="<i8")
    buf[:, 0] = cand[i]
    buf[:, 1] = j
    buf[:, 2:] = box[i].reshape(len(i), 4 * WIDTH)
    return i, j, cand, buf


def reduce_pairs(cand, i, lower):
    fail = np.zeros(len(cand), dtype=bool)
    fail[i[lower <= GAP]] = True
    return np.where(fail, 255, cand).astype("u1")


def brute(z, mat, sel):
    ranges = []
    for p in range(0, len(sel), 64):
        sl = slice(p, p + 64)
        diff = mat[sel[sl], None, :] - mat[None, :, :]
        rows = z[sl].reshape(-1, 1, 2 * WIDTH, 2)
        w = diff[:, :, 1:]
        bound = (
            diff[:, :, 0]
            - 2 * EXTRA
            + np.minimum(w * rows[:, :, :, 0], w * rows[:, :, :, 1]).sum(2)
        )
        ranges.append(bound)
    return np.concatenate(ranges)


def invalid(f, buf, mat):
    x = buf[:3]
    y = np.empty(len(x), dtype="<i8")
    for miss in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]:
        assert invoke(f, x, mat, y, miss) == 255
    for j, v in ((0, -1), (1, CLASSES), (2, -1), (3, Q + 1), (WORDS - 1, 2 * Q + 1)):
        t = x.copy()
        t[-1, j] = v
        assert invoke(f, t, mat, y) == 255
    return 8


@torch.no_grad()
def evaluate(func, folder, grid, prior, old):
    seed = prior["seed"]
    packet = torch.load(
        folder / f"grid_{seed}.pt", weights_only=True, map_location="cpu"
    )
    ref = read(f"crossing_{seed}_cold.json")["row"]
    assert ref["weights"] == {k: digest(v) for k, v in packet["weights"].items()}
    with torch.enable_grad():
        m = Speech("cold")
    m.load_state_dict(packet["weights"])
    mat, risk = weights(m)
    assert (
        risk == prior["accumulator"]
        and 2 * risk + GAP < 2**63
        and fingerprint(mat) == prior["model"]
    )
    x = (
        send(packet["h"], None, True)
        .numpy()
        .astype("<u2", order="C")
        .reshape(-1, WIDTH)
    )
    z = np.empty((*x.shape, 4), dtype="<i8")
    score = np.empty((len(x), CLASSES, 2), dtype="<i8")
    execute(func["fire_box"], x, grid, z)
    execute(func["fire_scores"], z, mat, score)
    assert fingerprint(z) == prior["boxes"] and fingerprint(score) == prior["scores"]
    first = decide(score)
    assert np.array_equal(first, decode(prior["answer"]))
    timings = []
    f = func["fire_pair"]
    for _ in range(5):
        tm = {}
        with timer(tm, "list"):
            i, j, cand, buf = shortlist(z, score)
            lower = np.empty(len(i), dtype="<i8")
        with timer(tm, "hia"):
            execute(f, buf, mat, lower)
        with timer(tm, "result"):
            ans = reduce_pairs(cand, i, lower)
        timings.append(tm)
    assert len(set(i.tolist())) == prior["deferred"] and (first[i] == 255).all()
    truth = brute(z, mat, cand)
    assert np.array_equal(truth[i, j], lower)
    truth[np.arange(len(x)), cand] = GAP + 1
    ok = (truth > GAP).all(1)
    assert np.array_equal(ok, ans != 255) and np.array_equal(
        ans[first != 255], first[first != 255]
    )
    label = decode(ref["test"]["prediction"])
    assert np.array_equal(ans[ok], label[ok])
    assert seed == old["seed"]
    pair = decode(old["arms"]["rest"]["steps"]) == 0
    return dict(
        seed=seed,
        before=prior["accepted"],
        accepted=int(ok.sum()),
        deferred=int((~ok).sum()),
        different=int((ok != pair).sum()),
        extra=int((ok & ~pair).sum()),
        incorrect=int((ans[ok] != label[ok]).sum()),
        comparisons=len(i),
        possible=len(x) * (CLASSES - 1),
        input_bytes=buf.nbytes,
        output_bytes=lower.nbytes,
        peak_single=buf[:MAX_ROWS].nbytes,
        refused=invalid(f, buf, mat),
        time=timings,
        checks=fingerprint(lower),
        answer=encode(ans),
    )


def run(asm, folder):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    p, q = read("guard_check.json"), read("count_refine_check.json")
    check(p["source"])
    check(q["source"])
    grid = constants()
    code = [
        "guard_pair_check.py",
        "guard_pair_src.py",
        "fire_pair.hepta",
        "GUARD_PAIR_PLAN.md",
        "guard_check.json",
        "count_refine_check.json",
    ]
    with tempfile.TemporaryDirectory() as tmp:
        func, meta = compile_all(
            asm, tmp, {"fire_pair": render, "fire_box": bounds, "fire_scores": scores}
        )
        assert all(meta[k] == p["programs"][k] for k in ("fire_box", "fire_scores"))
        rows = [
            evaluate(func, folder, grid, a, b)
            for a, b in zip(p["rows"], q["records"], strict=True)
        ]
    return dict(
        source={k: sha256(Path(k).read_bytes()).hexdigest() for k in code},
        program=meta["fire_pair"],
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(*map(Path, sys.argv[1:3])), separators=(",", ":"), allow_nan=False
        )
    )
