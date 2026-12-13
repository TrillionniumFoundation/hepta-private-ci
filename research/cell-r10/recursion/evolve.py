"""Two disjoint downstream tests per generation. Every writer is graded by its worker's next-batch reward."""
import os
for key in ["OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"]:
    os.environ[key] = "1"
import numpy as np
from ledger import HOME, ACTIONS, save, read, check
import rule

N = 64
G = 10
M = 4
SEED = 422157
INIT = 29
HALF = 9
STAGES = ["self", "frozen", "external", "uniform", "cold"]
ONE_STEP = ["frozen", "external"]
REW_SCALE = .004


def load(history=True):
    data, index = ("history.csv.gz", "history-index.csv") if history else ("holdout.csv.gz", "index.csv")
    records = read(HOME/data)
    summary = read(HOME/index)
    check(summary, records)
    n = np.array([int(v["n_gate"]) for v in records])
    gate, audit = [np.array([[int(v[k+str(j)])/int(v["n_"+count]) for j in ACTIONS] for v in records])
                   for k, count in [("g", "gate"), ("a", "audit")]]
    return summary, gate, audit, n


def prequential(generations, smooth):
    ids, gate, audit, n = load()
    x = rule.features(gate, n)
    y = rule.center(audit)/.04
    batches = np.repeat(np.r_[np.zeros(INIT, dtype=int), np.repeat(np.arange(1, 2*G+1), HALF)], M)
    assert len(ids) == INIT + G*2*HALF
    slates, all_rewards, fits = [], [], []
    for t in range(2*generations+1):
        start = (INIT + HALF*t)*M
        w = rule.readout(x[:start], y[:start], t-batches[:start])
        fits.append(w)
        if t == 2*generations:
            break
        run = slice(start, start+HALF*M)
        pred = rule.predict(x[run], w)
        # Offline cache only. Trajectories can gather credited entries for proposed indices only.
        r = rule.reward(pred, audit[run], smooth).mean(1)
        all_rewards.append(rule.reward(pred, audit[run]).reshape(len(w), HALF, M).mean(2))
        slates.append(r.round(12))
    return np.asarray(slates), np.asarray(all_rewards), np.asarray(fits)


def step(state, style, options, rewards):
    """Mutate the writer with a writer, then score only the resulting downstream edits."""
    worker, author, past_w, past_a = state
    n = len(worker)
    stage1, stage2 = rewards
    writers, x_author, slate = rule.proposals(worker, author, past_a, style, options)
    offers = np.column_stack([worker, slate[:, :, 1:].reshape(n, -1)])
    seen = stage1[offers]
    payoff = stage1[slate]
    pass1 = payoff.argmax(2)
    finalist = np.take_along_axis(slate, pass1[:, :, None], axis=2)[:, :, 0]
    credit = stage2[finalist]
    ix = np.arange(n)
    j = credit.argmax(1)
    next_author = writers[ix, j]
    candidate = finalist[ix, j]
    adopt = stage2[candidate] > stage2[worker]
    next_worker = np.where(adopt, candidate, worker)
    # Do not assign credit to proposals that were never evaluated.
    state2 = (next_worker, next_author,
              past_w + [(rule.PHI[offers], rule.center(seen)/REW_SCALE)],
              past_a + [(x_author, rule.center(credit)/REW_SCALE)])
    record = {"worker": worker, "author": author, "authors": writers,
              "offers": offers, "finalists": finalist, "new_worker": next_worker,
              "new_author": next_author}
    return state2, record


def rollout(slates, variant="code", envelope=False):
    rng = np.random.default_rng(SEED)
    seq = rng.random((len(slates)//2, 2, N, rule.P))
    logs = {style: [] for style in STAGES + ["swap_"+s for s in ONE_STEP]}
    for style in STAGES:
        state = (np.full(N, rule.ROOT), np.full(N, rule.ROOT), [], [])
        for g, tickets in enumerate(seq):
            r = slates[2*g:2*g+2]
            options = (*rule.preview(*state[:3], tickets, variant), variant)
            if style == "self":
                for alt in ONE_STEP:
                    _, record = step(state, alt, options, r)
                    logs["swap_"+alt].append(record)
            state, record = step(state, style, options, r)
            if style == "self" and envelope:
                record["intent"] = options[2]
                record["menu"] = options[0]
            logs[style].append(record)
    return {name: {k: np.stack([v[k] for v in items]) for k in items[0]}
            for name, items in logs.items()}


def pilot():
    """Development-only. No read of any R10 labels or gate scores."""
    ids, x, y, n = load()
    a = (INIT+6*2*HALF)*4
    for variant, mix in [("code",0.), ("effective",0.), ("coverage",0.), ("coverage",1.)]:
        slates, reward, fits = prequential(6, mix)
        logs = rollout(slates, variant)
        pred = rule.predict(rule.features(x[a:], n[a:]), fits[-1])
        R = rule.reward(pred, y[a:]).mean(1)
        opt = reward.mean((0, 2)).argmax()
        print(variant, "proxy", mix, "max_pre", opt, float(R[opt]), "avg", float(R.mean()),
              "std", float(R.std()), "root", R[rule.ROOT])
        for k, item in logs.items():
            w = item["new_worker"][-1]
            print(k, R[w].mean().round(6), len(set(w)), len(set(item["new_author"][-1])),
                  (item["new_author"] != logs["self"]["new_author"]).mean().round(3),
                  (item["new_worker"] != logs["self"]["new_worker"]).mean().round(3))
        fixed = y[a:, y[:a].mean(0).argmax()].mean()
        print("raw", y[np.arange(a, len(y)), x[a:].argmax(1)].mean(), "fixed", fixed)


if __name__ == "__main__":
    pilot()
