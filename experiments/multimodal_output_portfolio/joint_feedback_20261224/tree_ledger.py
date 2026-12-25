"""Replay a complete causal capital ledger for every common prefix of five-way orders."""
import json
import time
import sys
from pathlib import Path
from hashlib import sha256

from native_rebill import exercise, bind as binder, separate
from native_debit import bind as charges
from debit import UNIT, PRICES, reserve, debit
from rebill import rebill, CAP, REFUSE
from tree_policy import (torch, np, Law, Book, initialize, DESIGN, K, indices, codebook,
                         read, check_sources, digest, require)
from tree_policy_eval import lookup
from tree_safe_eval import transfer
from tree_reserve import cells


def ledger(book, adjust, charge):
    law = book.law
    i = book.i
    raw = (book.on[i]-book.off[i]).cumsum(1)
    out = np.zeros_like(book.cap)
    ok = np.zeros_like(book.good)
    records = [0]*6
    maps = {(0, 0): ((0,)*4, (0,)*4, UNIT*15)}
    for t in range(4):
        g = law.tree.raw[t]
        now = law.leaf[law.at[t]]
        before = np.zeros(len(now), int) if t == 0 else law.parent[t-1]
        off, prop = book.off[i, now, t], raw[now, t]
        require((off[g] == book.off[i, law.leaf, t]).all() and
                (prop[g] == raw[law.leaf, t]).all(), "observed signal")
        width = min(5**(t+1), K)
        step = K//width
        eligible = np.zeros((width, len(now)), bool)
        z = np.zeros((width, len(now), 4), np.int64)
        after = {}
        for h, p in enumerate(before.tolist()):
            base, signed = off[h].tolist(), prop[h].tolist()
            for a in range(width):
                state = (a//5 if t < 3 else a, p)
                records[0] += 1
                if state not in maps:
                    records[1] += 1
                    continue
                old, held, cash = maps[state]
                k = a%5 if t < 3 else 0
                witness = [abs(d)*k//4 for d in signed]
                raw_order = [adjust(b, CAP+x, CAP+d, k, w) for b, x, d, w in
                             zip(base, old, signed, witness, strict=True)]
                records[2] += 4
                if REFUSE in raw_order:
                    records[3] += 1
                    continue
                require(sum(raw_order) == sum(base) and max(raw_order) <= CAP, "daily margin")
                quantity = tuple(v*(16//u) for v, u in zip(raw_order, PRICES, strict=True))
                commit = reserve(charge, held, quantity, cash)
                require(commit is not None and cash-commit[1] == 16*sum(base), "debit")
                records[4] += 4
                delta = tuple(x+y-z for x, y, z in zip(old, raw_order, base, strict=True))
                require(sum(delta) == 0 and all(m == (w if d >= 0 else -w)
                        for m, d, w in zip(delta, signed, witness, strict=True)), "displacement")
                if t == 3:
                    require(not any(delta), "terminal displacement")
                after[a, h] = (delta, *commit)
                z[a, h] = raw_order
                eligible[a, h] = True
                records[5] += 1
        ix = g[law.tree.first]
        out[:, :, t] = np.repeat(z[:, ix], step, axis=0)
        ok[:, :, t] = np.repeat(eligible[:, ix], step, axis=0)
        maps = after
    allowed = np.logical_and.accumulate(book.good, axis=2)
    require(np.array_equal(ok, allowed) and np.array_equal(out[ok], book.cap[ok]), "book equality")
    names = ("attempts", "unreachable", "witnesses", "refused", "charges", "accepted")
    return dict(zip(names, records, strict=True)), out, ok


def plans(nominal, safe, i):
    p = list(cells(nominal["codes"], nominal["plans"][i]).values())
    p.extend(k["choices"] for k in safe["models"][i]["plans"])
    return p


@torch.no_grad()
def run(adjust, charge, maximum=None):
    fit, dev = read("tree-policy-plans.json"), read("tree-policy-evaluation.json")
    safe = read("tree-safe-plans.json")
    for r in (fit, dev, safe):
        check_sources(r)
    result = {}
    start = time.monotonic()
    for is_dev in (False, True):
        net, panel, _ = initialize(is_dev)
        law = Law(panel.tree)
        book = Book(net, panel, law)
        frozen = dev if is_dev else fit
        matched, missing = lookup(fit["codes"], codebook(panel))
        require(not any(missing), "histories")
        records, h = [], sha256()
        total = 0
        for i in range(min(maximum or len(DESIGN), len(DESIGN))):
            book.select(i)
            metrics, z, ok = ledger(book, adjust, charge)
            records.append(metrics)
            h.update(z.astype("<i8").tobytes())
            h.update(ok.tobytes())
            for p in plans(fit, safe, i):
                plan = transfer(p, matched)
                q = indices(plan, law)
                ix = np.arange(len(q))
                require(ok[q, ix].all() and (z[q, ix] == book.cap[q, ix]).all(), "decision")
                total += law.n
            book.cap = z
            for ix, name in ((0, "off"), (124, "on")):
                require(book.replay(ix) == frozen["reports"][i]["rows"][name], "settled endpoints")
            print(law.n, i, round(time.monotonic()-start, 2), flush=True)
        result["dev" if is_dev else "train"] = dict(calls={k:sum(z[k] for z in records) for k in records[0]},
             count=total, n=law.n, book=h.hexdigest(), networks=len(records))
    return result


if __name__ == "__main__":
    if sys.argv[1] == "host":
        print("scalar only", run(rebill, debit, 3))
    else:
        a, b, c = [Path(k) for k in sys.argv[1:]]
        images = [digest(a), digest(b), digest(c)]
        begin = time.monotonic()
        adjust, charge = binder(a, c), charges(b)
        checks = exercise(adjust)
        checks["isolated"] = separate(adjust)
        adjust.scales = adjust.issued = 0
        result = run(adjust, charge)
        require(images == [digest(a), digest(b), digest(c)], "binaries")
        files = ["prorate.py", "prorate.hia", "prorate-build.json", "quarter.hia", "quarter-build.json",
                 "native_quarter.py", "native_rebill.py", "rebill.py", "rebill.hia", "rebill-build.json", "native_debit.py",
                 "debit.py", "debit.hia", "debit-build.json", "tree_ledger.py", "tree_policy.py",
                 "tree_policy_eval.py", "tree_safe_eval.py", "tree_reserve.py", "tree-policy-plans.json",
                 "tree-policy-evaluation.json", "tree-safe-plans.json"]
        record = dict(images=images, scales=adjust.scales, issued=adjust.issued, seconds=time.monotonic()-begin, checks=checks,
                      sources={k:digest(k) for k in files}, **result)
        with Path("tree-ledger.json").open("x") as f:
            json.dump(record, f, sort_keys=True, indent=2)
            f.write("\n")
