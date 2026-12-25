"""Blind robust orders, followed by numerical validation and repricing on the original host."""
from pathlib import Path
import sys
import time

import numpy as np
import torch

from anchor_fixed import Replay, integer, start, next_state, compare, summarize
from blend import SETS, FEES
from blend_bank import physics
from hard_paths import pricing
from join_hard import readout
from offer import ce, gross
from offer_data import raw
from sure_math import layout, order, decide, Q, settlement
from terminal_edit import BOUNDS, episode
from terminal_math import SRC
from tower import file_hash, check, output, peak
from tower_directions import read, pair

NAMES = ["edit", "input", "signal"]
CASES = ["base", "visible"]+[k+"_"+a for k in NAMES for a in ("sure","full")]


def public_signal(raw_inputs, orders, seed):
    # All arithmetic here uses visible input and a frozen training order.
    observed = [np.asarray(v[1], np.int64) for v in raw_inputs[1:]]
    out = []
    for i,(mask,s) in enumerate(physics(observed)):
        check(np.array_equal(mask, layout()[i]), "mask")
        bank = np.stack((observed[i],*s)).astype(np.int64)
        u = np.array(seed[i], np.int64)
        check(u.shape == (3,) and u.sum() == Q and u.min() >= 0, "units")
        a, b = np.divmod(u@bank, Q)
        a = a+((2*b > Q) | ((2*b == Q) & ((a&1) == 1)))
        k, share = orders[i]
        if k >= 0:
            a = settlement(a, bank[SETS["signal"].index(k)], 0, share, Q)
        else:
            check([k,share] == [-1,0], "hold")
        check(np.array_equal(a[~mask], observed[i][~mask]), "no visible edit")
        out.append(a)
    return observed, out


def choose(obj, j, orders, seed, edits):
    """No access to targets in any portfolio decision."""
    inp = raw(obj.ctx, obj.ids[j])
    observed, sig = public_signal(inp, orders, seed)
    bundle, features = obj.case(j, "base")
    b = bundle[0]
    state = start(bundle, features)
    law = [integer(bundle,state)]
    masks = layout()
    transactions = [[],[],[]]
    words, signals = [], []

    def send(s, mode, side):
        z = b.head(s, mode, side)
        if not mode:
            words.append(z.argmax(-1).tolist())
            return
        i = mode-1
        lo, hi = BOUNDS[i]
        u = z.flatten().double()
        code = torch.round(32767.*u if mode == 2 else 127.5*(1.+u)).to(torch.int64).numpy()
        mask = masks[i]
        current = code[mask]
        offers = dict(edit=np.clip(current+edits[i][mask],lo,hi),
                      input=observed[i][mask], signal=sig[i][mask])
        credit, chosen = decide(code, observed[i][~mask], mask, offers, lo, hi)
        transactions[i].append((code, credit, chosen, offers))

    for k in range(4):
        send(state, k, 0)
    for a in range(8):
        mode = a//2
        v = b.head(state, mode, 2*(a%2)-1)
        if mode == 0:
            words.append(v.argmax(-1).tolist())
        # The observation uses the old decoder. A dummy score against the input is discarded.
        _, f, _, _ = readout(mode, v, inp[mode], True)
        signals.append(f)
        nxt = next_state(bundle, state, mode, f)
        law.append(integer(bundle,nxt))
        for c in range(8):
            send(nxt,c//2,2*(c%2)-1)
    reverse = []
    for h, mask in enumerate(masks):
        origin = sig[h][mask]
        endpoint = transactions[h][0][0][mask]
        shares, price, change = order(origin, endpoint, *BOUNDS[h], 0)
        check(price == 0 and not np.any(change), "against signal")
        reverse.append((shares, int(np.any(origin != endpoint))))
    return observed, sig, transactions, np.array(words), np.array(signals), np.array(law), reverse


def audit(obj, j, plans, counts, lower, clipped):
    observed, sig, trades, words, f, law, reverse = plans
    base, ref, errors, labels, old_words, old_feedback = episode(obj, j)
    check(np.array_equal(law,ref) and np.array_equal(words,old_words) and
          np.array_equal(f,old_feedback), "all states and tokens")
    scores = {k:base.copy() for k in CASES}
    for h,mask in enumerate(layout()):
        mode = h+1
        label = labels[h]
        check(len(trades[h]) == 17 and np.array_equal(observed[h][~mask],label[~mask]), "visible assumption")
        unit = len(mask)*(BOUNDS[h][1]-BOUNDS[h][0])**2
        for k,(z, credit, chosen, offers) in enumerate(trades[h]):
            e = z-label
            check(np.array_equal(e, errors[h][k]) and credit == e[~mask] @ e[~mask], "integer losses")
            err = e[mask]
            hidden = int(err @ err)
            active = SRC[:,mode] == k
            check(np.max(abs(1.-(credit+hidden)/unit-base[active,mode])) < 1.e-13, "match")
            scores["visible"][active,mode] = 1.-hidden/unit
            lower["visible"][active,mode] = credit/unit
            for name in NAMES:
                share, price, step = chosen[name]
                full = offers[name]-z[mask]
                a = counts[name][h]
                a["offers"] += 1
                a["nontrivial"] += int(np.any(full))
                a["moved"] += int(np.any(step))
                a["partial"] += int(share < Q)
                a["zero"] += int(share == 0)
                a["units"] += int(share)
                sure = name+"_sure"
                lower[sure][active,mode] = (credit-price)/unit
                for case,d in ((sure,step), (name+"_full",full)):
                    new = err+d
                    if case == sure:
                        check(int(new@new)-hidden <= price <= credit, "realized exposure")
                    scores[case][active,mode] = 1.-int(new@new)/unit
        src = sig[h]-label
        check(abs(scores["signal_full"][0,mode]-(1.-int(src@src)/unit)) < 1.e-13, "public endpoint")
        clipped[h] += int(np.count_nonzero(observed[h][~mask]-label[~mask]))
    rows = {}
    for name,q in scores.items():
        a = pricing(law,q)
        a["initial"] = q[0].tolist()
        rows[name] = a
        if name in lower:
            l = lower[name]
            check(np.all(q-base >= l-2.e-15) and l.min() >= 0., "path protection")
    return rows


@torch.no_grad()
def run(store, source, model, dst, phase):
    t = time.monotonic()
    names = ["SURE_EDIT.md","sure_edit.py","sure_math.py","tick_math.py","terminal_edit.py",
             "terminal_math.py","blend_bank.py","blend.py","anchor_fixed.py","offer_data.py",
             "ticks-training.json","blend-training.json","terminal-edit-training.json"]
    check(phase in ("training","evaluation"), "phase")
    if phase == "evaluation":
        names.extend(["sure-edit-training.json","ticks-evaluation.json","terminal-edit-evaluation.json"])
    names.extend(["blend-bank-"+phase+".json","tower-budget-"+phase+".json"])
    dest = store/("sure-edit-"+phase+".json")
    check(not dest.exists(), "new")
    for k in names:
        if k.endswith(".json"):
            check(all(file_hash(store/p) == h for p,h in read(store/k)["sources"].items()), "prior inputs")
    earlier = read(store/"terminal-edit-training.json")
    weights = store/"terminal-edit.npz"
    check(file_hash(weights) == earlier["edits"] and earlier["decisions"]["tree"]["protected"] == "plain2",
          "correction")
    with np.load(weights, allow_pickle=False) as a:
        edits = [a["plain2"+str(i)] for i in range(3)]
    orders = read(store/"ticks-training.json")["decisions"]["signal_fixed_0"]["order"]
    seed = read(store/"blend-training.json")["plans"]["signal_fixed_0"]["choices"][2]["units"]
    model0 = Replay(store,source,model,dst,phase)
    frozen = [choose(model0,j,orders,seed,edits) for j in range(8)]
    print("blind decisions", phase, time.monotonic()-t, peak(), flush=True)
    bank = store/("blend-bank-"+phase+".npz")
    check(file_hash(bank) == read(store/names[-2])["cache"], "text bank")
    with np.load(bank,allow_pickle=False) as a:
        text = a["text"][:,2]
    rev = np.array([r[-1] for r in frozen])
    data = {k:[] for k in CASES}
    counts = {k:[dict(offers=0,nontrivial=0,moved=0,partial=0,zero=0,units=0) for _ in range(3)] for k in NAMES}
    gaps = {k:[] for k in ("visible","edit_sure","input_sure","signal_sure")}
    off = [0]*3
    for j,plans in enumerate(frozen):
        lower = {k:np.zeros((73,4)) for k in gaps}
        rows = audit(model0, j, plans, counts, lower, off)
        for k,r in rows.items():
            data[k].append(r)
        for k,l in lower.items():
            floor = gross(l)
            check(floor.min() >= 0, "fee")
            gaps[k].append((float(floor.min()), float(floor[0])))
    summ = {k:summarize(v) for k,v in data.items()}
    tests = compare(data,summ)
    prior = read(store/("terminal-edit-"+phase+".json"))["summaries"]["base"]
    for k in ("hard_fixed","hard_budget","hard_direct"):
        check(abs(prior[k]["ce"]-summ["base"][k]["ce"]) < 2.e-12, "zero")
    costs = {k:dict(tree=min(x for x,y in v),direct=min(y for x,y in v)) for k,v in gaps.items()}
    for k,u in costs.items():
        check(all(tests[k][t]["worst"]+2.e-12 >= bound for t,bound in u.items()), "guarantee")
    def with_text(v):
        a = np.array([r["initial"] for r in v])
        a[:,0] = text
        return gross(a)-FEES[2]
    ref = with_text(data["signal_full"])
    ticks = read(store/("ticks-"+phase+".json"))["scores"]["signal_fixed"]
    check(abs(ce(ref)-ticks["ce"]) < 2.e-12, "fixed signal")
    direct = {k:dict(ce=ce(with_text(v)), vs_signal=pair(with_text(v),ref)) for k,v in data.items()}
    model0.verify()
    output(dest,dict(phase=phase,n=len(frozen),counts=counts,off_mask_errors=off,
           checks=dict(words=152, feedback=64, states=72, leaves=584, orders=1224),
           against_signal=dict(changed=0, requested=int(rev[...,1].sum()), units=int(rev[...,0].sum())),
           minimum=costs, summaries=summ, pairs=tests, with_dictionary=direct,
           seconds=time.monotonic()-t, peak_kib=peak(), sources={k:file_hash(store/k) for k in names}))


if __name__ == "__main__":
    run(*(Path(p) for p in sys.argv[1:5]), sys.argv[5])
