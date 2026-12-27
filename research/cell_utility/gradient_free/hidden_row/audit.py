"""Independent retained-row recomputation. No access to the owner's packet cache."""
from types import SimpleNamespace

import numpy as np

import hybrid as h
from ..hidden_kernel import audit as metrics
from ..hidden_reference import basis
from ..hidden_shares import audit as independent


def requantize(x, bits):
    if bits == 64:
        return x
    bound = np.max(np.abs(x[:, :-1]), axis=1, keepdims=True).astype(np.float32).astype(float)
    top = 2**(bits-1)-1
    normalized = np.divide(x[:, :-1], bound, out=np.zeros_like(x[:, :-1]), where=bound != 0)
    codes = np.clip(np.rint(normalized*top), -top, top)
    return h.augment((codes/top)*bound)


def inspect(data, geo, manifest, projected, bits, model, digest, test):
    parts = {}
    matrix, targets, weight = [], [], []
    for (t, actor), ids in manifest.items():
        x = projected[t][list(ids)]
        if actor != basis.PUBLIC:
            x = requantize(x, bits)
        encoded = independent.refit(geo.mapping, x, data.domains[t])
        g, n = parts.get(t, (0, 0))
        parts[t] = encoded+g, n+len(ids)
        matrix.append(geo.mapping.transform(x))
        targets.append(np.eye(10)[np.full(len(ids), data.domains[t])])
    for (task, _), ids in manifest.items():
        weight.append(np.full(len(ids), 336.9/parts[task][1]))
    settings = SimpleNamespace(d=geo.mapping.cfg.d, ridge=geo.ridge)
    other, check = independent.build(parts, data.domains, settings)
    inputs = np.vstack(matrix), np.vstack(targets), np.concatenate(weight), geo.ridge
    gap = float(np.abs(model-other).max())
    loss = abs(metrics.loss(*inputs, model)-metrics.loss(*inputs, other))
    changes = sum(int(np.sum((x @ model).argmax(axis=1) != (x @ other).argmax(axis=1)))
                  for x in test.values())
    return dict(integer=check == digest, difference=gap, loss_error=loss, changes=changes,
                verified=(check == digest and gap < 1e-7 and loss < 1e-9 and changes == 0))
