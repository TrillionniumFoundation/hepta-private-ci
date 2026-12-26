"""A frozen three-bias edit with a finite, observable terminal-action guard."""
from __future__ import annotations

import experiment as ex
from experiment import (CTX, BASE, E6, MODEL, OWN, codec, context, worlds, F,
                        Counter, defaultdict, np, Path, sha256, json, sys, time,
                        ProcessPoolExecutor)
from scipy.stats import beta

LABELS = ("e6", "unguarded", "deterministic", "guarded", "decoder_only")
TERMINAL = (0, 4, 5)
N = 1024
SEED = 429513873211972864
assert sha256(Path(ex.__file__).read_bytes()).hexdigest() == (
    "2c115f0bf53766671f0e6ca73ebddd11bdf59778dcc6f5c63ce79a208289e19c")
EDIT = np.zeros((3, 49))
EDIT[:, 48] = -23 / 64
CANDIDATE, RECEIPT = codec.apply(E6, EDIT, F(5, 8))
assert RECEIPT["changed_saved_coordinates"] == 3
assert codec.restore(CANDIDATE, E6, RECEIPT) == E6
PUBLIC_MODEL = codec.decode(CANDIDATE)
del PUBLIC_MODEL["nominal_raw"]
EDITED = CTX.deploy["NumpyPolicy"](PUBLIC_MODEL)


def children(public, state, action):
    """Include even zero-probability failures so the guard is independent of weights."""
    due = CTX.due_request(public, state, action)
    events = [None] if due is None else [
        {"failure": True, "observation_tick": due},
        {"observation": 0, "observation_tick": due},
        {"observation": 1, "observation_tick": due}]
    result = []
    for event in events:
        child = CTX.successor(public, state, action, event)
        assert child["tick"] == state["tick"]+1 and child["charges"] >= state["charges"]
        result.append(child)
    return result


def plan(public):
    """Only public/history data and two serialized policies, no evaluation law."""
    t = time.process_time()
    CTX.validate_public(public)
    nodes, cache, counts = {}, {}, Counter()

    def predict(state, edited):
        key = (context.canonical(state), edited)
        if key not in cache:
            scores = (EDITED if edited else BASE).predict(public, state)["q"]
            assert np.isfinite(scores).all()
            choice = int(np.argmax(np.where(CTX.legal(public, state), scores, -np.inf)))
            cache[key] = choice, scores
            counts["edited_forwards" if edited else "base_forwards"] += 1
        return cache[key]

    def visit(state):
        key = context.canonical(state)
        if key in nodes:
            return nodes[key]
        a, q = predict(state, False)
        if a in TERMINAL:
            nodes[key] = ((a,), True, a)
            return nodes[key]
        next_nodes = [visit(z) for z in children(public, state, a)]
        terminals = tuple(sorted(set(x for dest, _, _ in next_nodes for x in dest)))
        deterministic = len(next_nodes) == 1 and next_nodes[0][1]
        nodes[key] = (terminals, deterministic, a)
        return nodes[key]

    root = CTX.initial(public)
    visit(root)
    plans = {}
    for label in LABELS:
        chosen = {}
        def collect(state):
            key = context.canonical(state)
            if key in chosen:
                return
            if label == "unguarded":
                a = predict(state, True)[0]
            else:
                terminals, deterministic, a = nodes[key]
                if (label != "e6" and a not in TERMINAL and len(terminals) == 1
                        and (label != "deterministic" or deterministic)):
                    if label == "decoder_only":
                        a = terminals[0]
                    else:
                        b, z = predict(state, True)
                        q = predict(state, False)[1]
                        assert all(q[i] == z[i] for i in TERMINAL)
                        if b == terminals[0]:
                            a = b
                            counts[label+"_commit"] += 1
                        else:
                            counts[label+"_fallback"] += 1
            chosen[key] = a
            if a not in TERMINAL:
                for child in children(public, state, a):
                    collect(child)
        collect(root)
        plans[label] = chosen
    # Check the sufficient condition by traversing every baseline path,
    # independently of any probability model or the memoized terminal sets.
    def check(state, short):
        key = context.canonical(state)
        a = plans["e6"][key]
        terminated = dict(short)
        for label in LABELS[2:]:
            if label not in terminated:
                b = plans[label][key]
                if b in TERMINAL:
                    terminated[label] = (b, state["tick"], state["charges"])
                else:
                    assert b == a
        if a in TERMINAL:
            assert len(terminated) == 3
            for b, tick, fee in terminated.values():
                assert b == a and tick <= state["tick"] and fee <= state["charges"]
            counts["paths"] += 1
        else:
            for child in children(public, state, a):
                check(child, terminated)
    check(root, {})
    counts["cpu_s"] = time.process_time()-t
    return public, plans, counts


def eval_init():
    global NOMINAL
    NOMINAL = context.load_independent(codec.decode(E6)["nominal_raw"], 31)


def score(record):
    public, plans, _ = record
    t = time.process_time()
    rows = {}

    def run(oracle, actions):
        dist = defaultdict(F)
        positive = Counter()

        def walk(state, mass, fee):
            key = context.canonical(state)
            action = actions[key]
            positive[key] += 1
            if action in TERMINAL:
                if action == 0:
                    dist[-fee] += mass
                else:
                    p = F(oracle.posterior(state))
                    success = p if action == 5 else 1-p
                    dist[1-fee] += mass*success
                    dist[-1-fee] += mass*(1-success)
                return mass
            nxt = children(public, state, action)
            weights = [F(1)]
            if len(nxt) > 1:
                tick = state["tick"]
                predictive = oracle.belief(state) @ oracle.transitions[tick] @ oracle.emissions[tick]
                f = public["failure_probability"]
                raw = [F(f)] + [F(float((1-f)*p)) for p in predictive]
                assert abs(float(sum(raw))-1) < 1e-11
                weights = [w / sum(raw) for w in raw]
            calls = mass
            for z, weight in zip(nxt, weights, strict=True):
                if weight:
                    calls += walk(z, mass*weight, fee+F(z["charges"]-state["charges"]))
            return calls

        calls = walk(CTX.initial(public), F(1), F(0))
        assert sum(dist.values()) == 1 and 1 <= calls <= 7 and min(dist.values()) >= 0
        return {"payoff": dict(dist), "calls": calls}

    for law, obj in zip(ex.LAWS, (OWN, NOMINAL)):
        oracle = CTX.Oracle(public, obj, MODEL["confusion"])
        for label in LABELS:
            rows[law, label] = run(oracle, plans[label])
    return rows, time.process_time()-t


def analyze(rows):
    """Report contract rounding even when a finite-precision posterior breaks a tie."""
    result, diagnostics = {}, {}
    events = []
    for law in ex.LAWS:
        result[law] = {}
        diagnostics[law] = {}
        for label in LABELS:
            pooled = worlds.pool([r[law, label] for r in rows], ex.ETA)
            result[law][label] = {k: float(pooled[k]) for k in ("mean", "pooled_CVaR95", "calls", "J")}
            gain = []
            max_cdf_excess = F(0)
            for row in rows:
                base = row[law, "e6"]
                new = row[law, label]
                diff = defaultdict(F)
                for x,p in new["payoff"].items():
                    diff[x] += p
                for x,p in base["payoff"].items():
                    diff[x] -= p
                cdf = F(0)
                for x, d in sorted(diff.items()):
                    cdf += d
                    max_cdf_excess = max(max_cdf_excess, cdf)
                gain.append((sum(x*d for x,d in diff.items()), base["calls"]-new["calls"]))
            diagnostics[law][label] = dict(
                fewer_calls=sum(y > 0 for x,y in gain),
                more_calls=sum(y < 0 for x,y in gain),
                mean_drop=sum(x < 0 for x,y in gain),
                worst_mean_gain=float(min(x for x,y in gain)),
                worst_reward_cdf_excess=float(max_cdf_excess))
            if label == "guarded":
                events.append([x >= F(1, 200) and y >= F(1, 2) for x,y in gain])
        for label in LABELS:
            result[law][label]["delta"] = {k: result[law][label][k]-result[law]["e6"][k]
                                          for k in ("mean", "pooled_CVaR95", "calls", "J")}
    k = sum(all(v) for v in zip(*events))
    bound = float(beta.ppf(.05, k, len(rows)-k+1)) if k else 0.
    return result, diagnostics, dict(worlds=len(rows), both_laws_event=k,
                                    paired_event_probability_lower_95=bound)


def main():
    smoke = sys.argv[1:] == ["--smoke"]
    assert smoke or not sys.argv[1:]
    t = time.perf_counter()
    seed = 16981 if smoke else SEED
    trial = worlds.sample(seed, 8 if smoke else N, "guard")
    signature = lambda p: context.canonical({k: p[k] for k in worlds.DOMAIN})
    previous = {signature(p) for s,n in ((ex.SEEDS["train"], ex.TRAIN_N),
        (ex.SEEDS["test"], ex.TEST_N), (412, 2), (847, 3), (16981, 8))
        for p in worlds.sample(s, n, "previous")}
    if not smoke:
        assert not previous.intersection(map(signature, trial))
    with ProcessPoolExecutor(3) as pool:
        plans = list(pool.map(plan, trial, chunksize=12))
    seal = sha256()
    for public, actions, counts in plans:
        seal.update((context.canonical([public, actions])+"\n").encode())
    seal = seal.hexdigest()
    with ProcessPoolExecutor(3, initializer=eval_init) as pool:
        outputs = list(pool.map(score, plans, chunksize=12))
    table, checks, bound = analyze([o[0] for o in outputs])
    assert codec.restore(CANDIDATE, E6, RECEIPT) == E6
    print(json.dumps(dict(smoke=smoke, seed=seed, test=len(plans), plan_sha256=seal,
                          receipt=RECEIPT, source=codec.pin(Path(__file__).read_bytes()),
                          counts=sum((p[2] for p in plans), Counter()), metrics=table, checks=checks,
                          probability=bound, score_cpu_s=sum(o[1] for o in outputs),
                          wall_s=time.perf_counter()-t, adopted=False), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
