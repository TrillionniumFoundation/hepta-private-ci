"""Evaluate one real expanded network per method, with no task selector at inference."""
import argparse
from hashlib import sha256
from pathlib import Path
from statistics import median
import torch

from ..replay import check, save, snapshot, timed
from ..solve import batch, index, need, original, write
from ..source import FILES, VERSIONS, load
from .bank import build, install, observe

METHODS = ("shared", "isolated", "zero_prior", "bp", "gate_bp")


def inputs(tok, fixture, test):
    names = ("test_prefixes", "test_preservation") if test else ("train_prefixes", "dev_preservation")
    rows = [s+t["prompt"] for t in fixture["tasks"] for s in [""]+fixture[names[0]]]
    return batch(tok, rows+fixture[names[1]])


def metrics(raw, base, targets):
    need(torch.isfinite(raw).all())
    positive = raw[:-12].argmax(-1).reshape(6,-1)
    yes = positive == torch.tensor(targets)[:,None]
    ref = base[-12:].double().log_softmax(-1)
    keep = raw[-12:].double().log_softmax(-1)
    kl = (ref.exp()*(ref-keep)).sum(-1)
    return dict(hits=int(yes[:,0].sum()), prefixes=int(yes[:,1:].sum()),
                per_task=[[int(z[0]),int(z[1:].sum())] for z in yes],
                kept=int((ref.argmax(-1) == keep.argmax(-1)).sum()), kl=float(kl.mean()),
                max_kl=float(kl.max()))


@torch.no_grad()
def scoring(net, bank, data, panel, targets):
    with install(net, bank):
        z = net(**data).logits[index(data)]
    delta = float((z-panel.predict(net, bank)).abs().max())
    need(delta < .005)
    return metrics(z, panel.original, targets) | {"cache_error": delta}


def diagnostics(train, test, bank):
    gate = train.activations(bank)
    positive = gate[:24].reshape(6,4,6).transpose(0,1)
    mask = torch.eye(6, dtype=torch.bool).expand_as(positive)
    neg = torch.cat([positive[~mask], gate[-12:].flatten()])
    return dict(max_positive_error=float((positive[mask]-8).abs().max()),
                max_negative_error=float((neg+8).abs().max()),
                active_elsewhere=int((positive[~mask] > 0).sum()),
                active_keep=int((test.activations(bank)[-12:] > 0).sum()))


def timing(records):
    results = {}
    for method in METHODS:
        results[method] = {}
        for unit in ("cpu_ms", "wall_ms"):
            x = [clock[method][unit] for clock in records]
            results[method][unit] = dict(first=x[0], rounds=x[1:], median=median(x[1:]))
    return dict(summary=results, clocks=records, faster=(
        results["shared"]["cpu_ms"]["median"] < results["bp"]["cpu_ms"]["median"]))


def train(net, data, targets, base):
    solutions, times = {}, []
    for r in range(4):
        order = list(METHODS[r:]+METHODS[:r])
        if r % 2:
            order.reverse()
        entries = {"order":order}
        for method in order:
            (v, info), entries[method] = timed(lambda: build(net, data, targets, method))
            need(torch.isfinite(v).all())
            if r:
                need(torch.equal(solutions[method][0], v))
            else:
                solutions[method] = v, info
            check(net, base)
        times.append(entries)
        print("construction", r, "complete", flush=True)
    return solutions, timing(times)


def run(directory, repo):
    (net, tok, fixture, _, receipt), init = timed(lambda: load(directory, repo))
    base = snapshot(net)
    targets = []
    for task in fixture['tasks']:
        token, = tok(task['target_text'], add_special_tokens=False)["input_ids"]
        targets.append(token)
    data = inputs(tok, fixture, False)
    solutions, clocks = train(net, data, targets, base)
    clocks["initialize"] = init
    test = inputs(tok, fixture, True)
    known, held = observe(net, data), observe(net, test)
    default = metrics(held.original, held.original, targets)
    v = original(net)
    v[129:] = 0
    with write(net, v):
        old_deleted = metrics(net(**test).logits[index(test)], held.original, targets)
    check(net, base)
    rows = {}
    for method, (bank, info) in solutions.items():
        dev = scoring(net, bank, data, known, targets)
        gate = dev["hits"] == 6 and dev["kept"] >= 11
        raw = scoring(net, bank, test, held, targets)
        rows[method] = dict(info=info, dev=dev, test=raw, accepted=gate,
                            deployed=raw if gate else default,
                            gates=diagnostics(known, held, bank))
        check(net, base)
    primary = solutions["shared"][0]
    ablate = {}
    for label, groups in [
        ("alone", [[i] for i in range(6)]),
        ("prefix", [list(range(i+1)) for i in range(6)]),
        ("remove", [[j for j in range(6) if j != i] for i in range(6)]),
    ]:
        ablate[label] = []
        for ids in groups:
            z = scoring(net, primary[ids], test, held, targets)
            ablate[label].append(dict(retained=ids, score=z))
            check(net, base)
    use = rows["shared"]["deployed"]
    need(ablate["prefix"][-1]["score"] == rows["shared"]["test"])
    quality = dict(gate=rows["shared"]["accepted"], hits=use["hits"] == 6,
                   prefixes=use["prefixes"] >= 18, kept=use["kept"] == 12, kl=use["kl"] <= .005)
    root = Path(__file__).resolve().parents[1]
    code = {name: sha256((root/name).read_bytes()).hexdigest() for name in
            ("solve.py","source.py","replay.py","margin/update.py","joint/bank.py","joint/replay.py")}
    return dict(model=receipt["model"], revision=receipt["revision"], methods=rows, versions=VERSIONS,
                code=code, source=FILES, original=default, old_deleted=old_deleted,
                ablation=ablate, restored=True, adoptions=0, quality=quality), clocks


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--repository", default=".")
    args = p.parse_args()
    args.out.mkdir(exist_ok=False)
    r, t = run(args.model, args.repository)
    save(args.out/"results.json", r)
    save(args.out/"timing.json", t)
    print(r["quality"], t["faster"])
