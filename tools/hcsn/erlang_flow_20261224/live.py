"""Differentiate both physical state layers on the spike dataset and re-integrate."""

import copy
import json
import sys
import torch
from torch import nn
from torch.nn import functional as F
from physical import Physical
from shd import data, rank_scores


class Recognition(nn.Module):
    def __init__(self):
        super().__init__()
        self.physical = Physical([70, 24, 24])
        self.output = nn.Linear(24 * 8, 20)
        self.register_buffer("durations", torch.full((16,), 0.2))

    def forward(self, x, steps):
        b, state = self.physical(x.transpose(0, 1), self.durations, steps=steps)
        h = 6 * (b - 0.375)
        return self.output(h.unflatten(0, (8, 2)).mean(1).transpose(0, 1).flatten(1))


def run(path, seed):
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    (train, valid, test), people, _ = data(path)
    x, y = train
    v, label = valid
    q, gold = test
    new = (people == 4) | (people == 5)
    net = Recognition()
    target = F.one_hot(y, 20).to(x)
    opt = torch.optim.AdamW(net.parameters(), lr=0.003, weight_decay=0.001)
    rng = torch.Generator().manual_seed(seed + 500)
    best = None
    history = []
    initial = None
    for epoch in range(1, 9):
        for ids in torch.randperm(len(x), generator=rng).split(512):
            opt.zero_grad(set_to_none=True)
            F.mse_loss(net(x[ids], 1), target[ids]).backward()
            if initial is None:
                initial = [float(p.grad.norm()) for p in net.parameters()]
                assert min(initial) > 0
            nn.utils.clip_grad_norm_(net.parameters(), 1.0, error_if_nonfinite=True)
            opt.step()
        with torch.no_grad():
            rank = rank_scores(net(v, 1), label)
            history.append([rank[0], -rank[1]])
            if best is None or rank > best[0]:
                best = rank, epoch, copy.deepcopy(net.state_dict())
            print(seed, epoch, rank, flush=True, file=sys.stderr)
    net.load_state_dict(best[2])
    with torch.no_grad():
        rates = (0.05 + 0.6 * net.physical.clock.sigmoid()).tolist()
        rows = []
        for n in (1, 2, 4):
            pred = torch.cat([net(batch, n) for batch in q.split(512)])
            if n == 1:
                ref = pred
            decision = pred.argmax(1)
            rows.append(
                dict(
                    steps=n,
                    official=int((decision == gold).sum()),
                    unseen=int((decision[new] == gold[new]).sum()),
                    flips=int((decision != ref.argmax(1)).sum()),
                    deviation=float((pred - ref).abs().max()),
                )
            )
    return dict(
        seed=seed,
        epoch=best[1],
        parameters=sum(p.numel() for p in net.parameters()),
        initial_gradient_norms=initial,
        rates=rates,
        validation=history,
        refinement=rows,
    )


if __name__ == "__main__":
    for i in (701, 702, 703):
        print(json.dumps(run(sys.argv[1], i), allow_nan=False), flush=True)
