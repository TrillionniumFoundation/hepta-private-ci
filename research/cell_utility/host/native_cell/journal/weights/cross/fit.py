"""Learn only from seven structural demonstrations. The environment never enters this module."""
from time import perf_counter_ns as wall

import numpy as np
from stream_owner import require
from ...bridge import advance
from .port import edit, marker, quantize

PREFIX = (0, 1, 2, 4, 8, 16)
NATIVE = ("protected", "frozen", "linear", "shared_ls", "shared_bp", "raw_bp")
RULES = ("hand", "hand_reverse", "table", "nearest", "pooled", "partitioned")


def infer(data):
    require(tuple(x for x, _ in data[:6]) == PREFIX and all(y in (-1, 1) for _, y in data), "basis")
    default = data[0][1]
    active = [x for x, y in data[1:6] if y != default]
    require(len(active) == 3, "outside the declared structure")
    return sum(active), default, active[0] | active[1]


def representation(mask):
    return np.array([[2.0*f, 2.0*f] for f in marker(mask)]+[[-1.0, -3.0]])


def loss_grad(x, y, first, last):
    z = x@first
    h = np.clip(z, -1, 1)
    residual = (h@last[:-1]+last[-1]-y)/len(x)
    g_out = np.append(h.T@residual, residual.sum())
    g_in = x.T@((residual[:, None]*last[:-1])*(np.abs(z) < 1))
    return float((residual@residual)*len(x)/2), g_in, g_out


def iterative(x, y, first, last, *, train_hidden):
    a, b = first.copy(), last.copy()
    for _ in range(128):
        _, da, db = loss_grad(x, y, a, b)
        if train_hidden:
            a -= 0.25*da
        b -= 0.25*db
    return quantize(a, b)


def train(binary, data, metrics):
    def timed(name, fn):
        begin = wall()
        output = fn()
        metrics[name].update(prepared=1, prepare_ns=wall()-begin)
        return output

    x, y = timed("data", lambda: (np.array([marker(i)+[1] for i, _ in data], dtype=np.float64),
                                 np.array([z for _, z in data], dtype=np.float64)/4))
    mask, default, witness = timed("structure", lambda: infer(data))
    require(len(data) == 7 and data[-1][0] == witness, "separating query")
    first, last = timed("mapping", lambda: (representation(mask),
                                          np.array([-default/4, 0., 0.])))
    frozen = timed("frozen", lambda: quantize(first, last))
    heads = {"frozen": frozen}
    heads["protected"] = timed("protected", lambda: edit(binary, frozen, data, metrics["protected"]))
    heads["linear"] = timed("linear", lambda: quantize(np.eye(6, 5),
                              np.linalg.lstsq(x, y, rcond=None)[0]))
    heads["shared_ls"] = timed("shared_ls", lambda: quantize(first, np.linalg.lstsq(
        np.column_stack((np.clip(x@first, -1, 1), np.ones(len(x)))), y, rcond=None)[0]))
    heads["shared_bp"] = timed("shared_bp", lambda: iterative(x, y, first, last, train_hidden=False))

    def full():
        rng = np.random.default_rng(20261227)
        return iterative(x, y, rng.uniform(-0.5, 0.5, (6, 2)),
                         rng.uniform(-0.25, 0.25, 3), train_hidden=True)

    heads["raw_bp"] = timed("raw_bp", full)
    metrics["structure"].update(ls_equal=int(heads["shared_ls"] == heads["protected"]),
                                bp_equal=int(heads["shared_bp"] == heads["protected"]))
    return heads


def rules(folder, cell, data, metrics, source):
    mask, default, _ = infer(data)
    table = dict(data)
    toggled = data[-1][1] != default
    count = lambda x: (mask & x).bit_count()
    most = 1 if sum(table.values()) > 0 else -1

    def recurrent(group, subset, key):
        votes = "".join("D" if y > 0 else "S" for _, y in subset)
        path = folder/key
        out = advance(cell, path, source, votes, metrics[group])
        metrics[group].update(state_bytes=sum(p.stat().st_size for p in path.iterdir()))
        return 1 if out["decision"] == "D" else -1

    pooled = recurrent("pooled", data, "all")
    groups = [recurrent("partitioned", [(x, y) for x, y in data if min(2, count(x)) == i], str(i))
              for i in range(3)]
    return dict(hand=lambda x: -default if count(x) and (toggled or count(x) == 1) else default,
                hand_reverse=lambda x: -default if count(x) and (toggled or count(x)%2) else default,
                table=lambda x: table.get(x, most),
                nearest=lambda x: min(data, key=lambda z: (z[0]^x).bit_count())[1],
                pooled=lambda _: pooled, partitioned=lambda x: groups[min(count(x), 2)])
