"""Known and previously untouched CounterFact cases plus same-entity controls."""

import sys
import json
from pathlib import Path
import torch
from external_suite import atomic, array_hash
from external_select import load, parts
from subject_gate import gates, geometry
from vocab_model import Backbone, digest, timer
from universal_output import OutputGeometry, relation

MODES = ["subject", "relation", "binary", "template", "override"]


def evaluation(x, old, y, t):
    diff = x[:, y] - x[:, t]
    base = old.argmax(-1)
    top = x.argmax(-1)
    rest = x.clone()
    rest[:, y] = -torch.inf
    margin = x[:, y] - rest.max(-1).values
    keep = top == base
    a, b = [v[3:].double().log_softmax(-1) for v in (old, x)]
    kl = (a.exp() * (a - b)).sum(-1)
    return dict(
        target=bool(top[0] == y),
        para=int((top[1:3] == y).sum()),
        pair=int((diff[:3] > 0).sum()),
        near=int(keep[3:13].sum()),
        same=int(keep[13:].sum()),
        old=bool(base[0] == t),
        margins=margin[:3].tolist(),
        near_kl=float(kl[:10].mean()),
        same_kl=float(kl[10:].mean()),
        all_min=float(margin.min()),
        strict=bool((top[:3] == y).all() and keep[3:].all()),
        retained=keep[3:].int().tolist(),
    )


def substring(seq, query):
    return any(
        seq[i : i + len(query)] == query for i in range(len(seq) - len(query) + 1)
    )


@torch.no_grad()
def trial(m, bank, dictionary, cutoff, r, source):
    p, subject, _, new, old, para, near = parts(source)
    y, t = r["target"], r["old"]
    assert m.encode(new) == [y] and m.encode(old) == [t]
    clock = {}
    with timer(clock, "output"):
        v, meta = bank.solve(y)
    train = (
        [p]
        + [q + p for q in m.tasks["train_prefixes"]]
        + [subject + ": " + a for a in m.tasks["dev_preservation"]]
    )
    with timer(clock, "fit_inputs"):
        xt, _, _ = m.run(train, last_only=True)
    text = [p, *para, *near] + [
        subject + "\n" + a for a in m.tasks["test_preservation"]
    ]
    assert len(text) == 25 and len(train) == 16
    last = torch.tensor([len(m.encode(q)) - 1 for q in text])
    ix = torch.arange(len(last)), last
    hidden = []

    def capture(module, args):
        hidden.append(args[0][ix].clone())

    cb = m.norm.register_forward_pre_hook(capture)
    try:
        x, _, base = m.run(text, last_only=True)
    finally:
        cb.remove()
    assert len(hidden) == 1
    assert (m.head(m.norm(hidden[0])) - base).abs().max() < 1e-4
    triggers, a = gates(m, subject, text, dictionary, cutoff, clock, "entity")
    key = triggers[ix].clamp(0, 1)
    hard = torch.tensor(a["exact"], dtype=torch.float64)
    with timer(clock, "relation"):
        smooth, binary, report = relation(key, xt, x)
    template = torch.tensor(
        [substring(m.encode(s), m.encode(p)) for s in text], dtype=torch.float64
    )
    values = dict(
        subject=key, relation=smooth, binary=binary, template=template, override=hard
    )
    records = {}
    for method in MODES:
        g = values[method]
        if method == "override":
            at = hard.bool()
            result = base.clone()
            with timer(clock, "override"):
                max_other = base.clone()
                max_other[:, y] = -torch.inf
                result[at, y] = max_other[at].max(-1).values + 0.25
            err = 0.0
        elif v is None:
            result = base.clone()
            err = 0.0
        else:
            with timer(clock, method + "_cached"):
                cached = m.head(m.norm(bank.update(hidden[0], v, g)))

            def inject(module, args):
                z = args[0].clone()
                z[ix] = bank.update(z[ix], v, g)
                return (z,)

            with timer(clock, method + "_full"):
                cb = m.norm.register_forward_pre_hook(inject)
                try:
                    _, _, result = m.run(text, last_only=True)
                finally:
                    cb.remove()
            err = float((result - cached).abs().max())
            if err > 1.0e-4:
                raise ArithmeticError("full mismatch", err)
        aligned = g >= 1.0 - 1.0e-8
        protected = g <= 1.0e-8
        res = evaluation(result, base, y, t)
        if aligned.any():
            z = result[aligned].clone()
            main = z[:, y].clone()
            z[:, y] = -torch.inf
            minimum = float((main - z.max(-1).values).min())
        else:
            minimum = None
        if (
            method != "override"
            and v is not None
            and minimum is not None
            and minimum < 0.25
        ):
            raise ArithmeticError("uncertified margin", method, minimum)
        res.update(
            error=err,
            active=int(aligned.sum()),
            minimum=minimum,
            inactive=int(protected.sum()),
            max_off_error=float((result - base)[protected].abs().max())
            if protected.any()
            else None,
            activated=[
                int(aligned[:3].sum()),
                int(aligned[3:13].sum()),
                int(aligned[13:].sum()),
            ],
        )
        records[method] = res
    return dict(
        id=r["id"],
        clock=clock,
        base=evaluation(base, base, y, t),
        report=meta,
        linear=report,
        entity_error=a["error"],
        words=a["key_tokens"],
        arms=records,
        output=None if v is None else digest(v),
    )


def run(folder, path, out):
    torch.set_num_threads(1)
    torch.manual_seed(75024)
    out.mkdir(exist_ok=True)
    source = load(path)
    known = json.loads(Path("known_cases.json").read_text())
    third = json.loads(Path("robust_ids.json").read_text())
    groups = dict(known=known["known"], fresh=known["fresh"], third=third["items"])
    m = Backbone(folder)
    clock = {}
    with timer(clock, "geometry"):
        bank = OutputGeometry(m)
    with timer(clock, "key_table"):
        dictionary, c = geometry(
            m,
            [parts(source[row["id"]])[1] for group in groups.values() for row in group],
        )
    print("keys", c, flush=True)
    for name, group in groups.items():
        for start in range(0, len(group), 32):
            rows = group[start : start + 32]
            file = out / f"universal_{name}_{start}.json"
            plain = dict(
                group=name,
                start=start,
                source={
                    f: array_hash(Path(f + ".py"))
                    for f in [
                        "universal_output",
                        "universal_panel",
                        "subject_gate",
                        "vocab_model",
                        "vocab_math",
                        "external_select",
                    ]
                },
                ids=[r["id"] for r in rows],
                geometry=c,
            )
            data = (
                json.loads(file.read_text())
                if file.exists()
                else {**plain, "startup": clock, "records": []}
            )
            assert all(data[k] == v for k, v in plain.items())
            assert [r["id"] for r in data["records"]] == plain["ids"][
                : len(data["records"])
            ]
            for j, r in enumerate(rows):
                if j < len(data["records"]):
                    continue
                row = trial(m, bank, dictionary, c["cutoff"], r, source[r["id"]])
                data["records"].append(row)
                atomic(file, data)
                print(name, start + j, r["id"], row["report"]["feasible"], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
