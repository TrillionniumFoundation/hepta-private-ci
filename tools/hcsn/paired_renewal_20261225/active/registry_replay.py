"""Replay the complete set of distinct enabled (prompt, target) pairs at both widths."""

import sys
from pathlib import Path

import torch
from tokenizers import Tokenizer
from relation_data import sha
from relation_select import dataset, tokenize
from relation_results import read, check
from relation_physical import inputs
from relation_large import features
from universal_output import OutputGeometry
from large_core import EPS, WIDTH, WEIGHTS, TOKENIZER, read_weights, output
from large_device import directions
from vocab_model import Backbone, timer, digest
from external_suite import atomic


def active():
    reg = read("registry_routes.json")
    check(reg["sources"])
    triggers = []
    for name in ("dev", "test"):
        s = reg["splits"][name]
        goals = s["targets"]
        for row in s["candidates"]:
            triggers.append(sorted({goals[j] for j, *_ in row}))
    assert len(triggers) == 3072
    return triggers


def report(base, targets, actions, emit):
    a = []
    ys = []
    for j, values in enumerate(actions):
        for y in values:
            a.append(j)
            ys.append(y)
    assert len(a) > 0 and len(a) == len(ys)
    ix = torch.tensor(a)
    y = torch.tensor(ys)
    after = emit(ix, y)
    assert torch.isfinite(after).all()
    gap = after[torch.arange(len(y)), y]
    after[torch.arange(len(y)), y] = -torch.inf
    delta = gap - after.amax(1)
    assert (delta >= 0.25).all()
    b = base.argmax(-1).view(-1, 16)
    main = base.view(len(b), 16, -1)[:, 0]
    return dict(
        original=b.flatten().tolist(),
        enabled=len(a),
        min_margin=float(delta.min()),
        other_actions=sum(t != targets[j // 16] for j, t in zip(a, ys, strict=True)),
        target_gap=[
            float(row[t] - torch.cat([row[:t], row[t + 1 :]]).max())
            for row, t in zip(main, targets, strict=True)
        ],
    )


class Small:
    def __init__(self, small, large):
        self.m = Backbone(small)
        self.bank = OutputGeometry(self.m)
        self.rows = read("relation_physical.json")["rows"]
        self.cache = {}

    def run(self, i, cases, pool, actions):
        clock = {}
        test = inputs(pool, cases[0])[-1]
        idx = torch.arange(16), torch.tensor([len(self.m.encode(p)) - 1 for p in test])
        states = []

        def save(module, args):
            states.append(args[0][idx].clone())

        with timer(clock, "forward"):
            h = self.m.norm.register_forward_pre_hook(save)
            try:
                base = self.m.run(test, last_only=True)[-1]
            finally:
                h.remove()
        assert base.argmax(-1).tolist() == self.rows[i]["original"]
        with timer(clock, "directions"):
            for y in sorted({v for row in actions for v in row}):
                if y not in self.cache:
                    v, info = self.bank.solve(y)
                    assert info["feasible"]
                    self.cache[y] = v
        assert digest(self.cache[cases[0][2]]) == self.rows[i]["vector"]
        with timer(clock, "replay"):

            def emit(ix, y):
                shifted = self.bank.update(
                    states[0][ix],
                    torch.stack([self.cache[int(t)] for t in y]),
                    torch.ones(len(y)),
                )
                return self.m.head(self.m.norm(shifted))

            return dict(**report(base, [cases[0][2]], actions, emit), clock=clock)


class Large:
    def __init__(self, small, large):
        self.w = read_weights(large / "model.safetensors", "cpu")
        assert sha(large / "tokenizer.json") == TOKENIZER
        self.a = Tokenizer.from_file(str(large / "tokenizer.json"))
        self.b = tokenize(small)
        self.groups = read("relation_large.json")["groups"]
        self.cache = {}

    def run(self, i, cases, pool, actions):
        clock = {}
        with timer(clock, "forward"):

            def encode(s):
                u, v = (
                    self.a.encode(s, add_special_tokens=False).ids,
                    self.b.encode(s, add_special_tokens=False).ids,
                )
                assert u == v
                return u

            rows = [
                dict(ids=[encode(s) for s in inputs(pool, rec)[-1]]) for rec in cases
            ]
            _, z = features(self.w, rows, 0)
            assert digest(z) == self.groups[i // 8]["features"]
            base = output(self.w, z).flatten(0, 1)
        with timer(clock, "directions"):
            targets = [r[2] for r in cases]
            v, d = directions(self.w, torch.tensor(targets))
            assert digest(v) == self.groups[i // 8]["output"] and all(d["success"])
            self.cache.update({k: u.clone() for k, u in zip(targets, v, strict=True)})
            extra = sorted({k for row in actions for k in row if k not in self.cache})
            if extra:
                u, e = directions(self.w, torch.tensor(extra))
                assert all(e["success"])
                self.cache.update({k: t.clone() for k, t in zip(extra, u, strict=True)})
        with timer(clock, "replay"):

            def emit(ix, y):
                x = z.flatten(0, 1)[ix]
                size = (
                    (x - x.mean(-1, keepdim=True)).square().sum(-1) + WIDTH * EPS
                ).sqrt()
                return output(
                    self.w,
                    x + size[:, None] * torch.stack([self.cache[int(t)] for t in y]),
                )

            r = report(base, targets, actions, emit)
            a = self.groups[i // 8]["arms"]["original"]
            assert r["target_gap"] == [g[0] for g in a["margins"]]
            return dict(**r, clock=clock)


@torch.no_grad()
def run(mode, small, large, path, dest):
    torch.set_num_threads(1)
    n = {"small": 1, "large": 8}[mode]
    reg = read("relation_ids.json")
    order = reg["dev"] + reg["test"]
    triggers = active()
    files = [
        "registry_replay.py",
        "registry_routes.json",
        "relation_ids.json",
        "relation_physical.json",
        "relation_large.json",
        "relation_physical.py",
        "relation_large.py",
        "universal_output.py",
        "large_core.py",
        "large_device.py",
        "vocab_model.py",
    ]
    fixed = dict(
        sources={f: sha(f) for f in files},
        model=mode,
        weights=WEIGHTS if mode == "large" else read("relation_physical.json")["model"],
        batch=n,
        torch=str(torch.__version__),
    )
    info = read(dest) if dest.exists() else dict(**fixed, groups=[], starts=[])
    assert all(info[k] == v for k, v in fixed.items())
    groups = info["groups"]
    assert [x for g in groups for x in g["cases"]] == [
        r[0] for r in order[: len(groups) * n]
    ]
    clock = {}
    with timer(clock, "setup"):
        pool = dataset(path)
        runner = (Small if mode == "small" else Large)(small, large)
    info["starts"].append(dict(offset=n * len(groups), clock=clock))
    for i in range(len(groups) * n, 192, n):
        cases = order[i : i + n]
        q = runner.run(i, cases, pool, triggers[16 * i : 16 * (i + n)])
        groups.append(dict(cases=[r[0] for r in cases], **q))
        atomic(dest, info)
        if i % 8 == 0:
            print(mode, i, q["min_margin"], q["other_actions"], flush=True)


if __name__ == "__main__":
    run(sys.argv[1], *map(Path, sys.argv[2:]))
