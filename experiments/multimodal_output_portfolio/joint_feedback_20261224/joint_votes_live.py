"""Compress actual paid paths with exact integer capital and a single HIA ledger."""
import json
import os
from pathlib import Path
import sys
import numpy as np

from audience_bank import forecasters
from audience_coupling import moment
from audience_data import read
from audience_live import decode_text
from audience_utility import SPANS, check
from av_data import digest, dump
from dates_native import CHARGE
from dates_opt import FEES
from debit import UNIT, PRICES, reserve
from joint_votes import ORDER
from joint_votes_eval import locked, summaries
from joint_votes_fit import inputs, tasks
from native_debit import bind, ELF
from resource_opt import require


def split(weights):
    """Largest fractional remainders, with ties resolved by recorded candidate order."""
    a = np.array(weights)
    require(a.ndim == 2 and a.shape[1] <= len(ORDER) and a.min() >= 0.
            and abs(a.sum(1)-1.).max() < 1.e-10, "weights")
    x = a*UNIT
    p = np.floor(x).astype(np.int64)
    for u, v in zip(x, p):
        left = UNIT-int(v.sum())
        require(0 <= left <= len(v), "apportionment")
        order = np.argsort(v-u, kind="stable")
        v[order[:left]] += 1
    require((p.sum(1) == UNIT).all() and p.min() >= 0, "integer capital")
    return p


def replay(read_step, stop, prior, capital, debit):
    """Each call receives the current candidate drafts and Q24 charges, never their labels."""
    n = len(capital)
    before = prior[:, None, :]
    draft = prior.copy()
    held, cash = [(0,)*4]*n, [15*UNIT]*n
    fee = UNIT
    rows, records = [], []
    for t in range(4):
        fee -= CHARGE[t]
        require(fee >= 0, "observation")
        proposals, units = read_step(t)
        require(proposals.shape == (n, capital.shape[1], 378) and units.shape == (*capital.shape, 4)
                and units.dtype == np.int64 and units.min() >= 0 and units.max() <= UNIT, "snapshot")
        numerator = (units*capital[:, :, None]).sum(1)
        charge = numerator//UNIT
        # The same scale multiplies all contributions to this head, including mixtures of zero.
        factor = np.divide(charge*UNIT, numerator, out=np.zeros_like(numerator, dtype=float),
                           where=numerator > 0)
        require(factor.min() >= 0. and factor.max() <= 1., "round down")
        bills = [reserve(debit, h, a, c) for h, a, c in zip(held, charge.tolist(), cash, strict=True)]
        require(None not in bills, "physical debit")
        held, cash = zip(*bills)
        increment = np.einsum("ni,nij->nj", capital/UNIT, proposals-before)
        for m, (l, r) in enumerate(SPANS):
            draft[:, l:r] += factor[:, m:m+1]*increment[:, l:r]
        rows.append(draft.copy())
        records.append(np.column_stack((charge, np.array(cash)+fee)))
        before = proposals
        if stop(t):
            return np.stack(rows, 1), np.stack(records, 1)
    raise ValueError("explicit cutoff")


def settled(out, q, origin, capital, debit):
    def to(k):
        seen = []
        def step(t):
            require(t <= k and t == len(seen), "no future")
            seen.append(t)
            return out[:, t], q[:, t]
        result = replay(step, lambda t: t == k, origin, capital, debit)
        require(len(seen) == k+1, "all requested prefixes")
        return result
    drafts, receipts = to(3)
    check(drafts)
    for end in range(3):
        earlier, history = to(end)
        require(np.array_equal(history, receipts[:, :end+1]) and
                np.array_equal(earlier, drafts[:, :end+1]), "early return")
    used = receipts[:, :, :4]
    due = 16*UNIT - (used @ PRICES).cumsum(1) - (FEES*UNIT).astype(int)
    require(np.array_equal(due, receipts[:, :, 4]) and used.sum(1).max() <= UNIT and due.min() >= 0,
            "single book")
    return drafts, receipts


def run(root, image):
    book = locked()
    original = json.loads(Path("joint-votes-results.json").read_bytes())
    require(all(digest(k) == v for k, v in original["sources"].items()), "continuous results")
    pay = bind(image)
    calls = 0
    def debit(*args):
        nonlocal calls
        calls += 1
        return pay(*args)
    predictor = forecasters(read(root, "train"))[1][0]
    panels = {}
    size = 0
    for stage in ("cal", "outer"):
        data, output, q, d = inputs(root, stage, True)
        flag = predictor(read(root, stage)["x"][:, :4])[2]
        require(np.array_equal(flag, data["group"]), "initial visibility")
        law = data["law"]
        prior = d["lookup"][:, 4]
        n = len(prior)
        seeds = output.shape[1]
        values = {}
        meta = {}
        for name, (block, _, width) in [("L", ("single", None, 1)), *tasks()]:
            weights = np.ones((1, 1)) if name == "L" else np.array(book["models"][name]["x"])
            table = split(weights)
            label = flag.astype(int) if block != "single" else np.zeros(n, int)
            parts = []
            error, changed, charge_err = 0., 0, 0.
            for i in range(seeds):
                out = output[:, i, :, :width]
                paid = q[:, i, :, :width]
                live, receipts = settled(out, paid, prior, table[label], debit)
                ref = np.einsum("ni,ntij->ntj", weights[label], out)
                delta = np.einsum("ni,ntij->ntj", weights[label], paid)-receipts[:, :, :4]
                error = max(error, float(abs(live-ref).max()))
                charge_err = max(charge_err, float(abs(delta).max()))
                changed += int((decode_text(live) != decode_text(ref)).any(2).sum())
                parts.append(law.select(moment(live, receipts, d["y"], d["scale"])))
                size += n
            require(error <= (width+4.)/UNIT+1.e-10 and charge_err <= width+1.+1.e-10,
                    "cash and content error")
            values[name] = np.mean(parts, 0)
            meta[name] = dict(capital=table.tolist(), content=error, charge=charge_err, changed=changed)
        result = summaries(law, values)
        continuous = original["panels"][stage]["models"]
        for key, row in result["models"].items():
            meta[key]["max_ce"] = max(abs(row[tag]-continuous[key][tag]) for tag in
                                      ("lower", "independent", "upper"))
        panels[stage] = dict(**result, execution=meta)
        print(stage, size, calls, flush=True)
    require(calls == 40*size and size == (883+512)*3*13, "all records")
    return dict(panels=panels, calls=calls, rows=size, stops=4*size, elf=ELF,
                sources={k: digest(k) for k in ("joint_votes_live.py", "joint-votes-results.json",
                    "audience_coupling.py", "audience_live.py", "native_debit.py")})


if __name__ == "__main__":
    print(dump(Path("joint-votes-live.json"), run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1])))[:64])
