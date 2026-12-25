"""Retain successive rank-one edits and roll back the entire stream after evaluation."""

import csv
from pathlib import Path
import sys
import torch
from cell import BIAS, GAIN, flow
from data import split, audio_bank
from edit import solve_boundary, rank_write
from study import Classifier, write, recurrent


@torch.no_grad()
def run(task, fold, bank, expected):
    train, (valid, y), (test, labels) = split(task, fold, bank)
    net = Classifier(train[0].shape[-1], "dual")
    write(net, *train)
    net.double()
    valid, test = valid.double(), test.double()
    before = net(valid)
    prior = before.argmax(1)
    ids = (prior != y).nonzero().flatten()[:10].tolist()
    if ids != expected:
        raise ValueError("initial edit requests changed")
    other = torch.ones(len(y), dtype=torch.bool)
    other[ids] = False
    layer = net.layers[-1]
    start = torch.column_stack((layer.weight, layer.bias)).clone()

    def load(w):
        layer.weight.copy_(w[:, :-1])
        layer.bias.copy_(w[:, -1])

    def inputs(x):
        z = recurrent(net.layers[0](x.transpose(0, 1)), "dual")
        return torch.cat((z, torch.ones_like(z[..., :1])), dim=-1)

    keys = inputs(valid)
    source = inputs(train[0].double()).flatten(0, 1)
    gram = source.T @ source / len(source)
    gram.diagonal().add_(0.001)
    previous = net(test).argmax(1)
    for policy in ["plain", "weighted", "guard", "memory"]:
        w = start.clone()
        active = []
        history = []
        bounded = policy in ("guard", "memory")
        try:
            for i in ids:
                score = net(valid)[i]
                target = int(y[i])
                if int(score.argmax()) == target:
                    active.append(i)
                    history.append("indirect")
                    continue
                x = keys[:, i]
                u = x @ w.T
                b, a = flow(u[:-1])[1]
                shift = solve_boundary(
                    b,
                    a,
                    BIAS - GAIN * b - u[-1],
                    score,
                    net.head.weight[:, -len(b) :],
                    target,
                )
                if shift is None:
                    history.append("box")
                    continue
                metric = None if policy == "plain" else gram
                if policy == "memory" and active:
                    old = keys[:, active].flatten(0, 1)
                    metric = gram + 10 * (old.T @ old) / len(old)
                change = rank_write(x[:-1], x[-1], shift, metric)
                if change is None:
                    history.append("span")
                    continue
                load(w + change)
                candidate = net(valid).argmax(1)
                if candidate[i] != target:
                    raise ArithmeticError("repair failed")
                drift = int((candidate[other] != prior[other]).sum())
                if bounded and (
                    drift > 0.02 * int(other.sum())
                    or not torch.equal(candidate[active], y[active])
                ):
                    load(w)
                    history.append("veto")
                    continue
                w = w + change
                active.append(i)
                history.append("write")
            # Test outcomes enter only after all accept/reject decisions for this stream.
            current = net(valid).argmax(1)
            final = net(test).argmax(1)
            kept = int((current[active] == y[active]).sum())
            if bounded and kept != len(active):
                raise ArithmeticError("lost an accepted edit")
            record = dict(
                task=task,
                fold=fold,
                policy=policy,
                requests=len(ids),
                writes=history.count("write"),
                indirect=history.count("indirect"),
                veto=history.count("veto"),
                unreachable=history.count("box"),
                span=history.count("span"),
                retained=kept,
                correct_at_end=int((current[ids] == y[ids]).sum()),
                controls=int(other.sum()),
                control_flips=int((current[other] != prior[other]).sum()),
                test_n=len(test),
                test_before=int((previous == labels).sum()),
                test_after=int((final == labels).sum()),
                test_flips=int((previous != final).sum()),
                order=" ".join(history),
            )
        finally:
            load(start)
        assert torch.equal(net(valid), before) and torch.equal(
            net(test).argmax(1), previous
        )
        yield record


if __name__ == "__main__":
    torch.set_num_threads(1)
    bank = audio_bank(sys.argv[1])
    with Path(__file__).with_name("edits.csv").open() as f:
        rows = list(csv.DictReader(f))
    writer = None
    for task in ("digits", "pen", "audio"):
        for fold in range(6):
            expected = [
                int(r["row"])
                for r in rows
                if r["task"] == task
                and int(r["fold"]) == fold
                and int(r["anchors"]) == 0
            ]
            for record in run(task, fold, bank, expected):
                if writer is None:
                    writer = csv.DictWriter(
                        sys.stdout, list(record), lineterminator="\n"
                    )
                    writer.writeheader()
                writer.writerow(record)
