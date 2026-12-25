"""Compile an immutable finite-state policy from training prefixes only."""
from pathlib import Path
from hashlib import sha256
import os
import sys
import time
import json

from paid_reader import ROW, Book as Tables
from tree_policy import (read, digest, check_sources, require, torch, np, Law, Book, initialize,
                         indices, DESIGN)
from tree_exit import decode, ARMS, expiry
from tree_safe_eval import codes
from tree_ledger import ledger
from native_rebill import bind as binder
from native_debit import bind as charger


def probabilities(book, row):
    # Mask previously purchased color logits using precisely the current visible colors.
    z = book.z[row]
    p = book.p
    color = z[:, None, :, :4].masked_fill(p.command[:, :, None] == 0., -torch.inf).softmax(-1)
    other = [z[..., a:b].softmax(-1)[:, None].expand(-1, 4, -1, -1)
             for a, b in ((4, 8), (8, 33), (33, 43))]
    return torch.cat([color, *other], -1).numpy()*np.tri(4, dtype=np.float32)[..., None]


def encode_cell(book, codes_by_date, cap, dist, plan):
    law = book.law
    prices = book.ord
    pos = book.init+(cap[..., 1:]/prices[1:]*book.delta).cumsum(1)
    visible = np.tri(4, dtype=np.int64)[..., None]*cap[:, None]
    end = expiry(plan, law)
    cash = 15*2**24-16*cap.sum(2).cumsum(1)
    require(cash.min() >= 0 and pos.min() >= -1.e-6 and pos.max() <= 1.+1.e-6, "orders")
    out = bytearray()
    for t in range(4):
        ix = law.leaf[law.at[t]]
        ident = ix[law.tree.raw[t][law.tree.first]]
        for z in (np.minimum(end, t+1), visible[:, t], pos[:, t], dist[:, t], cash[:, t]):
            require(np.array_equal(z, z[ident]), "prefix determinism")
        for j, leaf in enumerate(ix):
            if end[leaf] < t:
                continue
            out += ROW.pack(t, codes_by_date[t][j], int(end[leaf] == t), int(cash[leaf, t]),
                            *visible[leaf, t].ravel().tolist(), *pos[leaf, t].tolist(),
                            *dist[leaf, t].ravel().tolist())
    return out


@torch.no_grad()
def export(home, images):
    begin = time.monotonic()
    home.mkdir(mode=0o700)
    files = ["paid_export.py", "paid_reader.py", "tree-exit-plans.json", "tree_exit.py", "tree_policy.py",
             "tree_ledger.py", "tree-ledger.json", "tree_safe_eval.py", "tree-cpu.json"]
    signed = {k:digest(k) for k in files}
    previous = read("tree-ledger.json")
    fixed = read("tree-exit-plans.json")
    for r in (previous, fixed):
        check_sources(r)
    require([digest(k) for k in images] == previous["images"], "image set")
    prorate, debit, quarter = images
    adjust, charge = binder(prorate, quarter), charger(debit)
    net, train, _ = initialize(False)
    law = Law(train.tree)
    c = codes(train)
    require(c[:3] == fixed["codes"], "observed training prefixes")
    book = Book(net, train, law)
    bindings = []
    match = sha256()
    for i, m in enumerate(fixed["models"]):
        book.select(i)
        _, z, legal = ledger(book, adjust, charge)
        match.update(z.astype("<i8").tobytes())
        match.update(legal.tobytes())
        dist = probabilities(book, i)
        row = {}
        for key in ARMS:
            plan = decode(m["actions"][key])
            ix = indices(plan["choices"], law)
            sel = np.arange(len(ix))
            require(legal[ix, sel].all(), "orders")
            cap = z[ix, sel]
            payload = encode_cell(book, c, cap, dist, plan)
            name = home/f"policy-{i}-{key}.bin"
            with name.open("xb") as f:
                f.write(payload)
            sig = sha256(payload).hexdigest()
            check = Tables(name, sig)
            row[key] = dict(sha=sig, nodes=len(check.raw), bytes=len(payload))
        bindings.append(row)
        print("model", i, sum(v["nodes"] for v in row.values()), round(time.monotonic()-begin, 3), flush=True)
    require(match.hexdigest() == previous["train"]["book"] and len(bindings) == len(DESIGN),
            "training book")
    require(all(digest(k) == v for k, v in signed.items()), "fixed")
    with Path("paid-export.json").open("x") as f:
        json.dump(dict(sources=signed, policies=bindings, row_bytes=ROW.size,
                       seconds=time.monotonic()-begin, ledger=match.hexdigest()), f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    os.umask(0o077)
    export(Path(os.environ["PAID_HOME"]), [Path(p) for p in sys.argv[1:]])
