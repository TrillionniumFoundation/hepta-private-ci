"""Independent CPU paired comparison on actual competing CounterFact relations."""

import sys
import json
from pathlib import Path
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer

from relation_select import dataset, pieces, sha, tokenize
from vocab_model import DIGESTS, timer, digest
from external_suite import atomic
from large_core import TOKENIZER, WEIGHTS, WIDTH, read_weights, run_layers, output
from large_device import (
    keymask,
    directions,
    interpolate,
    cached_bp,
    summary,
    logits,
    ratio,
    inject,
)


def group_inputs(cases, data, tok, other, fixture):
    rows = []

    def encode(text):
        a, b = [z.encode(text, add_special_tokens=False).ids for z in (tok, other)]
        if a != b:
            raise ArithmeticError("different tokenizers")
        return a

    for i, j, y, t in cases:
        k, r, raw = pieces(data[i])
        subject, competing, alt = pieces(data[j])
        assert k == subject and r != competing
        development = (
            [raw[0]]
            + [a + raw[0] for a in fixture["train_prefixes"]]
            + [k + ": " + a for a in fixture["dev_preservation"]]
        )
        tests = raw + data[i]["neighborhood_prompts"] + alt
        assert len(development) == len(tests) == 16
        rows.append(
            dict(
                id=i,
                keys=[encode(k), encode(" " + k)],
                ids=[encode(s) for s in development + tests],
            )
        )
    return rows


def features(weights, rows, start):
    seq = [z for r in rows for z in r["ids"][start : start + 16]]
    perm = sorted(range(len(seq)), key=lambda i: len(seq[i]))
    records = [
        run_layers(weights, [seq[k] for k in perm[i : i + 16]])
        for i in range(0, len(seq), 16)
    ]
    inv = torch.tensor(perm).argsort()
    return [
        torch.cat(parts)[inv].view(len(rows), 16, WIDTH)
        for parts in zip(*records, strict=True)
    ]


def batch(cases, data, tok, other, fixture, weights, bp_first):
    clock = {}
    with timer(clock, "prepare"):
        rows = group_inputs(cases, data, tok, other, fixture)
        mask = keymask(rows, "cpu")
        y = torch.tensor([s[2] for s in cases])
        t = torch.tensor([s[3] for s in cases])
    with timer(clock, "train_features"):
        x, z = features(weights, rows, 0)
    for kind in ["bp", "write"] if bp_first else ["write", "bp"]:
        with timer(clock, kind):
            if kind == "bp":
                params = cached_bp(weights, x, z, mask[:, :16], y)
            else:
                v, report = directions(weights, y)
                fit, err = interpolate(x)
    with timer(clock, "test_features"):
        a, b = features(weights, rows, 16)
        key = mask[:, 16:]
        base = output(weights, b)
        ref = base.argmax(-1)
        idx = torch.arange(len(rows))
        score = (F.pad(a, (0, 1), value=1.0) * fit[:, None, :]).sum(-1)
        assert bool((score[:, 0] > 3.99).all())
    terms = {}
    with timer(clock, "rate"):
        smooth = ratio(score)
    for arm, gate in (
        ("original", None),
        ("bp", None),
        ("entity", key),
        ("binary", key * (score > 0)),
        ("smooth", key * smooth),
        ("sigmoid", key * score.sigmoid()),
        ("override", None),
    ):
        with timer(clock, "score_" + arm):
            if arm == "original":
                current = base
            elif arm == "bp":
                current = logits(weights, a, b, key, params)
            elif arm == "override":
                current = base.clone()
                current[idx, :, y] = -torch.inf
                current[idx, :, y] = torch.where(
                    key, current.max(-1).values + 0.25, base[idx, :, y]
                )
            else:
                current = output(weights, inject(b, gate, v))
        check = summary(current, ref, y)
        if arm == "entity":
            rival = current.clone()
            rival[idx, :, y] = -torch.inf
            margin = current[idx, :, y] - rival.amax(-1)
            on = key & torch.tensor(report["success"])[:, None]
            assert bool((margin[on] >= 0.25).all())
            report["min_margin"] = float(margin[on].min()) if on.any() else None
        terms[arm] = check
    return dict(
        cases=[r["id"] for r in rows],
        clock=clock,
        first="bp" if bp_first else "write",
        bp=digest(params),
        fit=digest(fit),
        output=digest(v),
        features=digest(b),
        known=(ref[:, 0] == t).tolist(),
        write=report,
        key=key.int().tolist(),
        residual=err,
        arms=terms,
    )


def run(large, small, path, dest):
    torch.set_num_threads(1)
    reg = Path("relation_ids.json")
    groups = json.loads(reg.read_text())
    rows = groups["dev"] + groups["test"]
    checks = dict(
        sources={
            f: sha(f)
            for f in [
                "relation_large.py",
                "relation_select.py",
                "large_core.py",
                "large_device.py",
                "abandonment.py",
                "../quotes.py",
            ]
        },
        ids=sha(reg),
        weights=WEIGHTS,
        torch=str(torch.__version__),
        batch=8,
    )
    record = (
        json.loads(dest.read_text())
        if dest.exists()
        else dict(**checks, groups=[], starts=[])
    )
    assert all(record[k] == v for k, v in checks.items())
    done = record["groups"]
    assert [v for g in done for v in g["cases"]] == [
        i[0] for i in rows[: 8 * len(done)]
    ]
    start = {}
    with timer(start, "load"):
        data = dataset(path)
        tok = tokenize(small)
        assert (
            sha(small / "fixture.json") == DIGESTS["fixture.json"]
            and sha(large / "tokenizer.json") == TOKENIZER
        )
        fixture = json.loads((small / "fixture.json").read_text())
        other = Tokenizer.from_file(str(large / "tokenizer.json"))
        w = read_weights(large / "model.safetensors", "cpu")
    record["starts"].append(dict(row=8 * len(done), clock=start))
    print("start", len(done), flush=True)
    for j in range(len(done) * 8, len(rows), 8):
        result = batch(rows[j : j + 8], data, tok, other, fixture, w, len(done) % 2)
        done.append(result)
        atomic(dest, record)
        print(
            j,
            result["write"]["min_margin"],
            result["clock"]["write"],
            result["clock"]["bp"],
            flush=True,
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
