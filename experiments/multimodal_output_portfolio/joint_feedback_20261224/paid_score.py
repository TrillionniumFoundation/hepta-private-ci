"""Unpack the actual numerical offers and reconstruct the registered utilities."""
from pathlib import Path
from hashlib import sha256
import os
import time
import json

from tree_exit_eval import samples, panel_for, weights, NAMES
from tree_exit import ARMS, decode, price, expiry, switch
from tree_policy import np, torch, Law, read, digest, require, check_sources
from tree_safe_eval import codes, lookup
from paid_reader import Book, ROW
from debit import PRICES, UNIT


def evaluate(table, plan, law, panel, w, keys, expected, execution):
    n = law.n
    date = expiry(plan, law)[law.leaf]
    days = np.minimum(np.arange(4)[None], date[:, None])
    picked = np.full((n, 4), -1, np.int64)
    components = np.zeros((n, 4, 4))
    cash = np.zeros((n, 4))
    held = np.zeros((n, 4, 4))
    rows = [ROW.unpack(item) for item in table.raw]
    prices = np.asarray(PRICES)
    m = np.asarray([v[4:20] for v in rows], np.int64).reshape(-1, 4, 4)
    estimates = np.asarray([v[20:23] for v in rows])
    prob = np.asarray([v[23:] for v in rows], np.float32).reshape(-1, 4, 43)
    left = np.asarray([v[3] for v in rows], np.int64)
    require(np.all(left+16*m.sum((1, 2)) == 15*UNIT) and
            np.all(m.sum(1)*(16//prices) <= UNIT), "cash")
    packed = 0
    for t in range(4):
        at = np.flatnonzero(date >= t)
        if not len(at):
            continue
        key = np.asarray(keys[t])[law.tree.raw[t][at]]
        unique, group = np.unique(key, return_inverse=True)
        tags, where = np.array([table.tables[t][v] for v in unique]).T
        ix = where[group]
        require(np.array_equal(tags[group], date[at] == t) and
                not m[ix, t+1:].any() and not prob[ix, t+1:].any(), "time")
        picked[at, t] = ix
        packed += len(at)
        # Interpret four word distributions per purchased vintage. A future vintage
        # has an all-zero vector and an all-zero holding, with no influence on the sum.
        raw = torch.from_numpy(prob[ix])
        truth = panel.labels[at, None]
        mass = (raw[:, :, :4]*truth[:, :, :4]).sum(-1)
        for l, r in ((4, 8), (8, 33), (33, 43)):
            mass *= (raw[:, :, l:r]*truth[:, :, l:r]).sum(-1)
        base = panel.base[at, t]
        part = (mass-base[:, None]).double().numpy()
        qty = (m[ix]*(16//prices))/UNIT
        total = base.double().numpy()+(63./64.)*(qty[:, :, 0]*part).sum(1)
        require(total.min() > 0., "positive mass")
        e = np.column_stack((-np.log(total), (estimates[ix]-panel.y[at].numpy())**2))
        components[at, t] = e/panel.scale.numpy()
        cash[at, t] = ((15.-left[ix]/UNIT)/16.+(0., .25, .5, 1.)[t])/256.
        held[at, t] = qty.sum(1)
    at = np.arange(n)[:, None], days
    delivered = picked[at]
    require((delivered >= 0).all() and delivered.max() <= 65535, "reached")
    require(sha256(delivered.astype("<u2").tobytes()).hexdigest() == execution["trace"], "actual trace")
    net = 1.-components.sum(2)/8.-components.max(2)/2.-cash
    # The selected indices bind bytes and vintage-specific quantities. No neural inference here.
    diffs = [price(law, net, plan["stop"], w)-expected["ce"],
             w@net[at].mean(1)-expected["mean"], w@cash[at].mean(1)-expected["cost"],
             *(w@components[at].mean(1)-expected["heads"]), *(w@held[at].mean(1)-expected["holdings"])]
    return np.abs(diffs), packed


def run(home, root):
    start = time.monotonic()
    torch.set_num_threads(1)
    names = ["paid-execution.json", "paid-export.json", "tree-exit-plans.json", "tree-exit-evaluation.json",
             "paid_reader.py", "paid_score.py", "tree_exit.py", "tree_exit_eval.py", "tree_safe_eval.py"]
    signed = {k:digest(k) for k in names}
    z, cards, frozen, judged = [read(k) for k in names[:4]]
    for r in (z, cards, frozen, judged):
        check_sources(r)
    inputs = samples(root)
    results = {}
    for name in NAMES:
        raw, ids = inputs[name]
        panel = panel_for(inputs["train"][0], raw)
        law = Law(panel.tree)
        keys = codes(panel)
        mapping, missing = lookup(frozen["codes"], keys[:3])
        require(not any(missing), "transfer")
        w, _ = weights(ids)
        trace = decoded = 0
        bound = np.zeros(11)
        for i, model in enumerate(frozen["models"]):
            for arm in ARMS:
                table = Book(home/f"policy-{i}-{arm}.bin", cards["policies"][i][arm]["sha"])
                record = judged["panels"][name]["models"][i][arm]
                action = switch(decode(model["actions"][arm]), mapping)
                errors, count = evaluate(table, action, law, panel, w, keys, record, z["groups"][name][i][arm])
                bound = np.maximum(bound, errors)
                decoded += count
                trace += 4*law.n
        results[name] = dict(errors=bound.tolist(), deliveries=trace, positions=decoded)
        print(name, trace, decoded, bound.max(), round(time.monotonic()-start, 2), flush=True)
        require(bound.max() < 1.e-8, "output parity")
    require(all(digest(k) == v for k, v in signed.items()), "fixed inputs")
    with Path("paid-score.json").open("x") as f:
        json.dump(dict(seconds=time.monotonic()-start, groups=results, sources=signed),
                  f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    run(Path(os.environ["PAID_HOME"]), Path(os.environ["GRID_ROOT"]))
