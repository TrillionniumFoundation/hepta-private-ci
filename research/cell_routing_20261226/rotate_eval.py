"""Evaluate a fixed distribution of committees and assess each realized draw."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from pointer_fit import key
from prefix import HERE, require
from retail_pointer import reference, split
from rotate import RUNS, HEADS, schedule, batch_vote
from scale import evaluations
from switch_fit import UNNAMED, signals

PIN = "fe1a974c133a4ce66a46a65c75877206fdea1fa36776b9bb68d2a9bad4c4c09c"
NAMES = ("combined", "combined_free", "each", "each_free", "rule", "always", "unnamed")


def selectors(row):
    plans = np.asarray([x[0] for x in row["combined"]]).reshape(2,1)
    local = np.asarray(row["each"])[:,:,0].T
    control = np.array([0,65535,UNNAMED])[:,None]
    return np.vstack((plans.repeat(RUNS,1), local, control.repeat(RUNS,1)))


def score(test, catalog, heads, suppliers, gate):
    hits = np.zeros_like(gate)
    full = np.zeros_like(gate)
    used = np.zeros_like(gate)
    queried = np.zeros_like(gate)
    for goal, seen in test:
        panel = []
        for c in seen:
            votes = (heads @ c.x.T).argmax(axis=1)
            win, work = batch_vote(votes[suppliers], np.full(RUNS, len(c.x)))
            take = (gate >> signals(c)) & 1
            used += take*work
            queried += take
            choice = np.where(take, win, c.rule[0])
            for k in np.unique(choice):
                item = c.products[k]
                require(catalog[item]["product_id"] == item and catalog[item]["variants"],
                        "simulated lookup")
            panel.append((c, choice))
        require(len({c.order for c, _ in panel}) == len(panel), "seen twice")
        solved = np.zeros_like(gate)
        for c, choice in panel:
            if c.order in goal:
                solved += np.array([p in goal[c.order] for p in c.products])[choice]
        hits += solved == len(goal)
        if all(len(a) == 1 for a in goal.values()):
            full += solved == len(goal)
    return np.stack([hits, full, used, queried])


def detail(v):
    return dict(total=int(v.sum()), average=str(F(int(v.sum()),len(v))),
                minimum=int(v.min()), maximum=int(v.max()), draws=v.tolist())


def summary(by_user, base, den):
    hits = by_user[:,0]
    a, b, work, votes = by_user.sum(axis=0)
    d = hits-base
    mean = d.sum(axis=1)
    accept = (a > 203) & (b >= 151) & (work <= 3346) & (d.min(axis=0) >= 0)
    choose = (a.sum() > RUNS*203 and b.sum() >= RUNS*151 and
              work.sum() <= RUNS*3346 and mean.min() >= 0)
    macro = sum(F(int(q), n*RUNS) for q,n in zip(hits.sum(axis=1), den, strict=True))/36
    return dict(hit=detail(a), full=detail(b), work=detail(work), called=detail(votes),
                account_delta=mean.tolist(), macro=str(macro), pass_average=bool(choose),
                pass_draws=int(accept.sum()), draws_loss=int((d.min(axis=0)<0).sum()),
                losing=int((mean<0).sum()), winning=int((mean>0).sum()))


def main(tau, retail, folder):
    raw = (HERE/"rotate_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "plans")
    z = json.loads(raw)
    for k, h in z["source"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest() == h, "frozen code")
    orders, catalog, owners, goals = reference(retail)
    test = evaluations(tau, orders, owners, goals)
    den, table = [], []
    for fold, row in enumerate(z["folds"]):
        heads = np.load(folder/f"fold{fold}.npy", allow_pickle=False)
        require(key(heads) == row["digest"], "model")
        members = schedule(fold)[:,:HEADS]
        mask = selectors(row)
        for u in split(owners, fold)[1]:
            den.append(len(test[u]))
            table.append(score(test[u], catalog, heads, members, mask))
    a = np.stack(table)
    require(a.shape == (36,4,len(NAMES),RUNS) and sum(den) == 284, "panel")
    base = a[:,0,NAMES.index("rule")]
    before = json.loads((HERE/"switch_results.json").read_bytes())["observed"]["rule"]
    require(np.all(base == np.asarray(before["by_owner"])[:,None]), "control change")
    result = {n:summary(a[:,:,i], base, den) for i,n in enumerate(NAMES)}
    require(np.all(a[:,3,NAMES.index("always")].sum(axis=0) == 482), "full calls")
    out = dict(pin=PIN, results=result, trials=den, draws=RUNS,
               source={k:sha256((HERE/k).read_bytes()).hexdigest() for k in (
                   "rotate_eval.py", "scale.py", "switch_results.json")})
    print(json.dumps(out, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
