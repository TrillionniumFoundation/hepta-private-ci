"""Physical replay of full, safe and first feasible step sizes on the frozen 96."""

from pathlib import Path
import json
import sys
import torch
from external_suite import array_hash, atomic
from external_select import load, parts
from vocab_model import Backbone, timer, digest
from universal_output import OutputGeometry
from universal_panel import evaluation, substring
from amplitude import closed, diagnostic


@torch.no_grad()
def evaluate(m, bank, case, data, ref):
    i, y, t = case["id"], case["target"], case["old"]
    p, s, _, _, _, para, near = parts(data[i])
    texts = [p, *para, *near] + [s + "\n" + z for z in m.tasks["test_preservation"]]
    toks = [m.encode(text) for text in texts]
    keys = [m.encode(s), m.encode(" " + s)]
    on = torch.tensor([any(substring(row, k) for k in keys) for row in toks])
    assert on.tolist() == [True] * 3 + [False] * 10 + [True] * 12
    ix = torch.arange(25), torch.tensor([len(row) - 1 for row in toks])
    clock = {}
    with timer(clock, "geometry"):
        v, meta = bank.solve(y)
    assert meta["feasible"] and digest(v) == ref["output"]
    hidden = []

    def observe(module, args):
        hidden.append(args[0][ix].clone())

    callback = m.norm.register_forward_pre_hook(observe)
    try:
        with timer(clock, "base"):
            base = m.run(texts, last_only=True)[-1]
    finally:
        callback.remove()
    assert len(hidden) == 1
    h = hidden[0]
    with timer(clock, "amplitude"):
        exact, safe, proof = closed(bank, h[on], y, v)
    arms = {}
    for name, u in [
        ("full", torch.ones_like(exact)),
        ("safe", safe),
        ("first", exact),
        ("override", None),
    ]:
        if u is None:
            with timer(clock, name):
                output = base.clone()
                output[on, y] = -torch.inf
                output[on, y] = output[on].amax(-1) + 0.251
            err = 0.0
        else:
            g = torch.zeros(25, dtype=torch.float64)
            g[on] = u
            with timer(clock, name):
                small = m.head(m.norm(bank.update(h, v, g)))

            def hook(module, args):
                out = args[0].clone()
                out[ix] = bank.update(out[ix], v, g)
                return (out,)

            callback = m.norm.register_forward_pre_hook(hook)
            try:
                with timer(clock, name + "_physical"):
                    output = m.run(texts, last_only=True)[-1]
            finally:
                callback.remove()
            err = float((output - small).abs().max())
            if err >= 1e-4:
                raise ArithmeticError((i, name, err))
        result = evaluation(output, base, y, t)
        gap = output[on, y].clone()
        others = output[on].clone()
        others[:, y] = -torch.inf
        gap -= others.amax(-1)
        if gap.min() < 0.25 or not torch.equal(output[~on], base[~on]):
            raise ArithmeticError(i, name, float(gap.min()))
        assert [result[k] for k in ("target", "para", "near", "same")] == [
            True,
            2,
            10,
            0,
        ]
        if name == "full":
            assert abs(result["same_kl"] - ref["arms"]["subject"]["same_kl"]) < 1e-6
        a, b = [r[on].double().log_softmax(-1) for r in (base, output)]
        kl = (a.exp() * (a - b)).sum(-1)
        arms[name] = dict(
            margin_min=float(gap.min()),
            margin_max=float(gap.max()),
            main=float(kl[0]),
            para=float(kl[1:3].mean()),
            same=float(kl[3:].mean()),
            error=err,
            on=int(on.sum()),
            same_changes=12 - result["same"],
            near_changes=10 - result["near"],
            fraction=float(u.mean()) if u is not None else None,
        )
    return dict(id=i, proof=proof, clock=clock, arms=arms)


def run(folder, data, out):
    torch.set_num_threads(1)
    m = Backbone(folder)
    bank = OutputGeometry(m)
    pool = load(data)
    ids = json.loads(Path("robust_ids.json").read_text())["items"]
    files = [Path(f"universal_third_{i}.json") for i in [0, 32, 64]]
    ref = sum([json.loads(p.read_text())["records"] for p in files], [])
    fixed = dict(
        diagnostic=diagnostic(),
        source={
            str(p): array_hash(p)
            for p in files
            + [
                Path(f)
                for f in [
                    "amplitude.py",
                    "amplitude_panel.py",
                    "universal_output.py",
                    "robust_ids.json",
                    "vocab_model.py",
                ]
            ]
        },
        torch=str(torch.__version__),
    )
    result = json.loads(out.read_text()) if out.exists() else dict(**fixed, rows=[])
    assert all(result[k] == v for k, v in fixed.items())
    rows = result["rows"]
    for j, (case, prior) in enumerate(zip(ids, ref, strict=True)):
        assert case["id"] == prior["id"]
        if j < len(rows):
            assert rows[j]["id"] == case["id"]
            continue
        item = evaluate(m, bank, case, pool, prior)
        rows.append(item)
        atomic(out, result)
        print(
            j,
            item["id"],
            [round(arm["same"], 5) for arm in item["arms"].values()],
            flush=True,
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
