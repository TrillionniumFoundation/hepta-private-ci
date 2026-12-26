"""Exact KL projection with a logit shortlist and a certificate for excluding the tail."""

from pathlib import Path
import sys, math, json
import torch
from kl_projection import MARGIN, project, one_score
from relation_results import read, check
from relation_data import Corpus, sha
from projection_cache import restore
from vocab_model import timer, Backbone, digest

ARMS = ["bounded", "single", "shortlist", "dense"]


def changes(z, y, m=MARGIN):
    if (
        z.ndim != 2
        or z.shape[1] < 2
        or z.dtype != torch.float64
        or not 0 <= y < z.size(1)
        or not 0 <= m <= 50
    ):
        raise ValueError("shape, target or margin")
    # As with one_score, the caller certifies finite inputs.
    c = math.exp(m)
    k = min(4, z.size(1) - 1)
    index = torch.arange(len(z), device=z.device)
    result = []
    while len(index):
        b = z if len(index) == len(z) else z[index]
        score, word = b.topk(k + 1, 1)
        # Remove the target if selected, otherwise ignore the last candidate.
        keep = torch.arange(k, device=z.device)
        place = (word == y).to(torch.long)
        offset = place.cumsum(1)[:, :k]
        columns = keep + offset
        rival = score.gather(1, columns)
        col = word.gather(1, columns)
        target = b[:, y : y + 1]
        norm = torch.maximum(rival[:, :1], target)
        weight = (rival - norm).exp()
        t = (target - norm).exp()
        ratio = (weight.cumsum(1) + t) / (c + 1 + keep.to(z))
        tau = torch.maximum(ratio.amax(1, keepdim=True), t / c)
        cap = tau.log() + norm
        ok = target >= rival[:, :1] + m
        done = ok | (weight[:, k - 1 :] < tau * (1 - 1e-12))
        if k == z.size(1) - 1:
            done = torch.ones_like(done)
        use = done[:, 0]
        targetnew = torch.where(ok, target, cap + m)
        new = torch.where(ok, rival, torch.minimum(rival, cap))
        result.append((index[use], col[use], new[use], targetnew[use]))
        index = index[~use]
        k = min(z.size(1) - 1, 2 * k)
    return result


def apply(z, y, rows):
    out = z.clone()
    for ids, col, new, target in rows:
        out[ids[:, None], col] = new
        out[ids, y] = target[:, 0]
    return out


def stress():
    errors = []
    levels = []
    rng = torch.Generator().manual_seed(6117)
    for n in [2, 3, 5, 6, 9, 10, 17, 37, 128, 1025, 50304]:
        z = torch.randn((9, n), generator=rng, dtype=torch.float64)
        y = n // 2
        z[0] = 0
        z[1] = -30000
        z[2, y] = 1000.0
        z[3, y] = -10000.0
        z[4, ::2] = 200.0
        z[5] = -1.0
        z[5, y] = -1.0 + MARGIN
        z[6] *= 300
        z[7] = torch.arange(n).double() * 0.1
        for m in [0.0, MARGIN, 1.25]:
            expected = project(z, y, m, full=True)[0]
            patch = changes(z, y, m)
            assert torch.equal(
                torch.cat([p[0] for p in patch]).sort().values, torch.arange(len(z))
            )
            got = apply(z, y, patch)
            err = float((got - expected).abs().max())
            assert err < 1e-10, (n, m, err)
            levels.append(len(patch))
            errors.append(err)
    return dict(count=len(errors) * 9, max_error=max(errors), max_depth=max(levels))


def atomic(out, data):
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n")
    tmp.replace(out)


@torch.no_grad()
def run(small, path, cache, out):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True)
    tests = stress()
    print(tests, flush=True)
    c = Corpus(small, path)
    m = Backbone(small)
    hdr = read(cache / "header.json")
    check(hdr["sources"])
    assert digest(m.head.weight.double()) == hdr["model"]
    files = [
        "top_project.py",
        "TOP_PLAN.md",
        "kl_projection.py",
        "projection_cache.py",
        "proj_index.json",
    ]
    fixed = dict(
        model=hdr["model"],
        torch=str(torch.__version__),
        sources={p: sha(p) for p in files},
        tests=tests,
        order=ARMS,
    )
    dest = out / "top_results.json"
    d = read(dest) if dest.exists() else dict(fixed=fixed, rows=[])
    assert d["fixed"] == fixed
    for i, r in enumerate(c.records):
        if i < len(d["rows"]):
            assert d["rows"][i]["id"] == r[0]
            continue
        x, _ = restore(cache, c, i)
        y = r[2]
        z = m.head(m.norm(x)).double()
        assert torch.isfinite(z).all() and torch.equal(
            z.argmax(1), torch.as_tensor(c.base[i])
        )
        clock = {}
        start = i % 4
        for k in ARMS[start:] + ARMS[:start]:
            with timer(clock, k):
                if k == "bounded":
                    ref = project(z, y)[0]
                elif k == "single":
                    one = one_score(z, y)
                elif k == "shortlist":
                    patches = changes(z, y)
                else:
                    dense = apply(z, y, changes(z, y))
        assert torch.equal(apply(z, y, patches), dense)
        err = float((ref - dense).abs().max())
        assert (
            err < 1e-10 and (one.argmax(1) == y).all() and (dense.argmax(1) == y).all()
        )
        done = [len(p[0]) for p in patches]
        assert sum(done) == 16
        d["rows"].append(
            dict(id=r[0], clock=clock, done=done, error=err, head=digest(z))
        )
        atomic(dest, d)
        if i % 32 == 0 or i == 191:
            print(i, done, err, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
