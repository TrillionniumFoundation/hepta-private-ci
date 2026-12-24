"""Independent low-rank covariance identities and review of frozen character runs."""

from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean, median
import torch

from quadratic_readout import MIX, pack_class, unpack_class, factor, lower_cost_linear, scoring
from spectral_head import compress


def algebra():
    torch.manual_seed(163)
    p = 9
    samples = [
        pack_class(torch.randn(n, p, dtype=torch.double) * s)
        for n, s in [(4, 0.5), (21, 2.0), (11, 0.8)]
    ]
    f = factor(samples, p)
    line = lower_cost_linear(samples, p)
    x = torch.randn(35, p, dtype=torch.double)
    ref = scoring(f, x)
    prior = x.new_tensor([s.n for s in samples])
    prior /= prior.sum()
    mu, c = zip(*(unpack_class(s, p) for s in samples))
    P = sum(a * b for a, b in zip(prior, c, strict=True))
    L = torch.linalg.cholesky(P)
    inv = torch.linalg.inv(L)
    for j, b in enumerate(MIX):
        penalty = []
        for r in range(p + 1):
            h, e = compress(f, line, b, r, torch.double)
            assert h.bytes() == 8 * len(samples) * (p + 1 + (p + 2) * r)
            penalty.append(e)
            z = h.scores(x)
            if not r:
                torch.testing.assert_close(z, x @ line[0] + line[1])
            if r == p:
                delta = z - ref[:, j]
                assert (delta - delta.mean(1, keepdim=True)).abs().max() < 1e-9
                assert e.max() == 0
            if b == 1:
                continue
            for i, a in enumerate(c):
                V = b * P + (1 - b) * a
                d, Q = torch.linalg.eigh(inv @ V @ inv.T)
                order = (d - 1 - d.log()).argsort(descending=True)
                d[order[r:]] = 1
                U = L @ Q
                R = (U * d) @ U.T
                diff = x - mu[i]
                ratio = torch.linalg.solve(R, V)
                dist = 0.5 * (ratio.trace() - p - torch.linalg.slogdet(ratio).logabsdet)
                torch.testing.assert_close(e[i], dist, atol=1e-10, rtol=1e-9)
                # Compare absolute scores after reinstating the two common offsets.
                target = prior[i].log() - 0.5 * (
                    torch.linalg.slogdet(R).logabsdet
                    + (diff * torch.linalg.solve(R, diff.T).T).sum(1)
                )
                base = z[:, i] - 0.5 * (
                    torch.linalg.slogdet(P).logabsdet + (x * torch.linalg.solve(P, x.T).T).sum(1)
                )
                torch.testing.assert_close(base, target, atol=1e-8, rtol=1e-11)
        assert torch.stack(penalty).diff(dim=0).max() < 1e-12


def check():
    for p, h in [
        ("kana_source.py", "0c4d056e7b8ad1d0da0cabb95b07839562dcfe388a473caffc62215dcf10fdf2"),
        ("spectral_head.py", "2c035af4b603ae1947cf05a1bd96bbbe46bf77a1460d1254dd6d3ba6c5e18ad5"),
        ("kana_bench.py", "f3f6496a532124d7de6ecd8cff14edf11348d163fd04cb475c7c54eff0962e4c"),
        ("kana_pairs.json", "3c2aa98a083427912bf13491bc035d6fe57875c5c42c14ffe2db5c118263852d"),
        ("kana_replay.json", "659b28177885346f4f77b1e2c7614807a3de38537e70faf0795bc9045b49fc7b"),
    ]:
        assert sha256(Path(p).read_bytes()).hexdigest() == h, p
    a, b = [json.loads(Path("kana_" + x + ".json").read_text()) for x in ["pairs", "replay"]]
    assert a["dataset"] == b["dataset"] and len(a["dataset"]) == 6
    assert a["device"] == b["device"] == "cpu" and a["domain"] == b["domain"] == "kana"
    assert tuple(a["mixtures"]) == MIX
    assert b["epochs"] == 6 and b["budgets"] == dict(compact=547884, full=2146392)
    keys = []
    for seed, y in zip([11, 37, 83, 127, 211], b["results"], strict=True):
        assert seed == y["seed"]
        plan = ["affine", "tanh", "boundary"]
        random.Random(seed).shuffle(plan)
        keys.extend((seed, k) for k in plan)
        for label, arm in y["arms"].items():
            assert (
                arm["images"] == b["budgets"][label] // 785
                and arm["payload"] == 785 * arm["images"]
            )
            assert arm["summary"]["pred"] == y["arms"]["full"]["summary"]["pred"]
    for (seed, k), x in zip(keys, a["results"], strict=True):
        assert (seed, k) == (x["seed"], x["kind"])
        assert x["storage"] == 516820 and len(x["results"]) == 4
        for tag, n in [("new_validation", 2500), ("validation", 5000)]:
            v = x[tag]
            assert len(v["correct"]) == 4 and min(v["correct"]) >= 0 and max(v["correct"]) <= n
            assert v["choice"] == v["correct"].index(max(v["correct"]))
        assert sorted(a["rank"] for a in x["ranks"]) == [0, 4, 16, 64, 320]
        full = x["results"][2]
        for q in x["ranks"] + x["results"]:
            assert len(bytes.fromhex(q["hash"])) == 32
            assert len(q["counts"]) == 2 and all(0 <= z <= 5000 for z in q["counts"])
        last = float("inf")
        for q in sorted(x["ranks"], key=lambda y: y["rank"]):
            assert 0 <= q["residual"] <= last
            last = q["residual"]
            assert q["bytes"] == 40 * (321 + 322 * q["rank"]) and min(q["fit"], q["cpu"]) > 0
            assert sum(q["counts"]) - sum(full["counts"]) == q["fixed"] - q["broken"]
            assert 0 <= q["fixed"] + q["broken"] <= q["changed"] <= 10000
            if q["rank"] == 320:
                assert q["changed"] == 0 and q["hash"] == full["hash"] and q["error"] < 0.001
            if not q["rank"]:
                assert q["hash"] == x["results"][-1]["hash"]

    def pc(rows):
        return [round(mean(r[i] for r in rows) / 50, 3) for i in (0, 1)] + [
            round(mean(map(sum, rows)) / 100, 3)
        ]

    for k in ["affine", "tanh", "boundary"]:
        rows = [r for r in a["results"] if r["kind"] == k]
        print(k, "new+fit", median(r["new"] + r["fit"] for r in rows))
        for i, mix in enumerate(MIX):
            print(mix, pc([r["results"][i]["counts"] for r in rows]))
        for v in ["new_validation", "validation"]:
            print(
                v,
                pc([r["results"][r[v]["choice"]]["counts"] for r in rows]),
                [MIX[r[v]["choice"]] for r in rows],
            )
        for n in (0, 4, 16, 64, 320):
            t = [q for r in rows for q in r["ranks"] if q["rank"] == n]
            print(
                n,
                pc([q["counts"] for q in t]),
                median(q["cpu"] for q in t),
                *(sum(q[v] for q in t) for v in ["changed", "fixed", "broken"])
            )
    for label in ["compact", "full"]:
        rows = [r["arms"][label] for r in b["results"]]
        for k in ("bp", "summary", "estimated"):
            print(
                label,
                k,
                pc([q[k]["test"] for q in rows]),
                median(
                    q[k]["fit"]
                    + (q["feature"] if k != "summary" else 0)
                    + (b["new_moments"] if k != "bp" else 0)
                    for q in rows
                ),
            )


if __name__ == "__main__":
    torch.set_num_threads(1)
    algebra()
    check()
