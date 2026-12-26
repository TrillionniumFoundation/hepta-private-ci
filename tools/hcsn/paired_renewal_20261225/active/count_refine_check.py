"""Check all selected models and endpoint fixtures. No predicted labels enter the receiver."""

from pathlib import Path
import tempfile, json, sys
from hashlib import sha256
import torch
from count_native_src import program, N
from native_check import build
from count_native_check import table
from count_refine import send, receive, transport, features, decide, box
from contact_speech import Speech, excess
from soft_record import encode, decode
from vocab_model import timer, digest
from relation_results import check, read


def fixtures(m):
    edge = torch.arange(N, dtype=torch.float64)
    boundary = (edge + 0.5) / N
    test = torch.cat(
        [
            boundary,
            boundary - 1.0e-16,
            boundary + 1.0e-16,
            torch.linspace(0.0, 1.0, N + 1),
            torch.tensor([1.0e-50, 1.0e-12, 1.0e-8]),
        ]
    )
    g = torch.Generator().manual_seed(21588)
    total = 64 * 12 * 16
    h = torch.cat([test, torch.rand(total - len(test), generator=g)]).reshape(
        64, 12, 16
    )
    for rest in [False, True]:
        state = None
        for i in range(4):
            ids = send(h, state, rest)
            center, state = receive(ids, state, rest)
            lo, hi = state
            for p in [center, h, lo, hi]:
                assert ((lo <= p) & (p <= hi)).all()
            l, r = box(m, lo, hi)
            for p in [
                center,
                h,
                lo,
                hi,
                lo + torch.rand(h.shape, generator=g) * (hi - lo),
            ]:
                feat = features(m, p, excess(p, 0.0))
                assert ((feat >= l) & (feat <= r)).all()
    return dict(scalar=total, rounds=4, interfaces=2)


def assess(m, h, f, g, t, rest):
    stats = []
    idx = torch.arange(len(h))
    state = None
    output = torch.full_like(idx, -1)
    stop = torch.full_like(idx, 4)
    saved = []
    for i in range(4):
        c = {}
        values = h[idx]
        with timer(c, "sender"):
            ids = send(values, state, rest)
        with timer(c, "hia"):
            recovered, p = transport(f, g, t, ids)
        with timer(c, "receiver"):
            center, region = receive(recovered, state, rest)
            choice, ok, lower, (l, r) = decide(m, center, region)
            output[idx[ok]] = choice[ok]
            stop[idx[ok]] = i
            next_ids = idx[~ok]
            state = tuple(v[~ok] for v in region)
        stats.append(
            dict(
                round=i,
                sent=len(idx),
                accepted=int(ok.sum()),
                bytes=p.nbytes,
                feedback=(len(idx) + 7) // 8,
                wire=sha256(p.tobytes()).hexdigest(),
                timing=c,
            )
        )
        saved.append((idx, region, choice, ok, lower, l, r))
        idx = next_ids
        if not len(idx):
            break
    return stats, output, stop, idx, saved


def audit(m, h, baseline, actual):
    stats, output, stop, idx, saved = actual
    X = features(m, h, excess(h, 0.0))
    scores = m.head(X)
    assert torch.equal(scores.argmax(1), baseline)
    for row, (ids, (lo, hi), choice, ok, low, l, r) in zip(stats, saved, strict=True):
        assert ((lo <= h[ids]) & (h[ids] <= hi)).all()
        assert ((l <= X[ids]) & (X[ids] <= r)).all()
        correct = choice == baseline[ids]
        assert correct[ok].all()
        real = scores[ids, choice][:, None] - scores[ids]
        low = low.clone()
        real.scatter_(1, choice[:, None], 1.0e9)
        low.scatter_(1, choice[:, None], 1.0e9)
        slack = real - low
        assert slack.min() >= -1.0e-10
        row.update(
            mismatch=int((~correct).sum()),
            accepted_mismatch=int((~correct & ok).sum()),
            min_margin=float(low[ok].min()) if ok.any() else None,
        )
    output[idx] = scores[idx].argmax(1)
    assert torch.equal(output, baseline)
    counts = sum(r["bytes"] for r in stats)
    requests = sum(r["feedback"] for r in stats)
    fallback = len(idx) * h[0].numel() * 8
    return dict(
        rounds=stats,
        fallback=len(idx),
        fallback_bytes=fallback,
        total=counts + requests + fallback,
        feedback=requests,
        steps=encode(stop.numpy().astype("u1")),
        answer=encode(output.numpy().astype("u1")),
    )


@torch.no_grad()
def experiment(f, g, t, folder, seed, j, manifest):
    q = torch.load(folder / f"grid_{seed}.pt", map_location="cpu", weights_only=True)
    row = read(f"crossing_{seed}_cold.json")["row"]
    assert {k: digest(v) for k, v in q["weights"].items()} == row["weights"]
    with torch.enable_grad():
        m = Speech("cold")
    m.load_state_dict(q["weights"])
    h = q["h"]
    assert digest(h) == manifest["drive"] and manifest["seed"] == seed
    assert (q["pred"].numpy() == decode(row["test"]["prediction"])).all()
    tests = fixtures(m)
    data = {}
    for rest in [False, True][:: (-1) ** j]:
        raw = assess(m, h, f, g, t, rest)
        result = audit(m, h, q["pred"], raw)
        if not rest:
            assert result["rounds"][0]["mismatch"] == manifest["all"][-1]
        data["rest" if rest else "nearest"] = result
    return dict(seed=seed, tests=tests, arms=data)


def run(assembler, folder):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    prior = read("count_native_check.json")
    check(prior["source"])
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
        records = [
            experiment(*code, t, folder, seed, j, prior["rows"][j])
            for j, seed in enumerate([431, 773, 991])
        ]
    source = {
        p: sha256(Path(p).read_bytes()).hexdigest()
        for p in [
            "REFINE_COUNT_PLAN.md",
            "count_refine_check.py",
            "count_refine.py",
            "count_native_check.json",
            "count_native_check.py",
            "count_native_table.json",
        ]
    }
    return dict(source=source, records=records)


if __name__ == "__main__":
    print(
        json.dumps(
            run(*map(Path, sys.argv[1:3])), separators=(",", ":"), allow_nan=False
        )
    )
