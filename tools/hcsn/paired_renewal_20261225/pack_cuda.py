"""Prepare a deterministic, public-data-only CUDA replay with a CPU double oracle."""

import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch
import torch.nn.functional as F

from deploy import restore
from sensors import data


def pack(archive, dest):
    torch.set_num_threads(1)
    train, _, test, _ = data("cpu", Path(archive).read_bytes())
    n = 512
    ids = torch.randperm(len(train[0]), generator=torch.Generator().manual_seed(103))[
        :n
    ]
    x, y = (q[ids] for q in train)
    v, t = test
    net = restore().double()
    keys = list(net.parameters())
    a = x.double().requires_grad_()
    ref = net(v.double()).detach()
    loss = F.cross_entropy(net(a), y, reduction="sum")
    dx, *grad = torch.autograd.grad(loss, [a, *keys])
    with torch.no_grad():
        weights = [p.clone() for p in keys]
        for p, g in zip(keys, grad):
            p.sub_(0.002 / n * g)
        after = F.cross_entropy(net(a), y)
    arrays = [*weights, net.table, x, y, v, t, ref, dx, *grad]
    flat = np.concatenate([p.detach().numpy().flatten().astype("<f4") for p in arrays])
    assert flat.size == 1782 + 480 + 512 * 97 + 2947 * 103 + 512 * 96 + 1782
    chunks = []
    for i, block in enumerate(np.array_split(flat, 2)):
        d = block.tobytes()
        (dest / f"part{i}.bin").write_bytes(d)
        chunks.append(dict(bytes=len(d), sha256=hashlib.sha256(d).hexdigest()))
    return dict(
        fit_rows=n,
        test_rows=len(v),
        correct=int((ref.argmax(1) == t).sum()),
        initial_mean_ce=float(loss.detach() / n),
        updated_mean_ce=float(after),
        chunks=chunks,
    )


if __name__ == "__main__":
    print(json.dumps(pack(sys.argv[1], Path(sys.argv[2])), indent=2))
