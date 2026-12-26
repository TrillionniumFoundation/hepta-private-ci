"""Online CPU sensitivity and deterministic no-observation run compilation.

A post-hoc mechanism probe on the frozen 1024 worlds. No new confirmation set.
"""
from __future__ import annotations

import guard as g
from guard import (ex, CTX, BASE, EDITED, OWN, MODEL, F, context, worlds, json, Path,
                   sha256, ProcessPoolExecutor, np, time)
from statistics import median

METHODS = ("original", "guarded", "decoder_only", "suffix_original", "cached", "suffix_cached")
REPEATS = 5
PRIOR = json.loads(Path(g.__file__).with_name("guard_metrics.json").read_text())
assert PRIOR["source"] == ex.codec.pin(Path(g.__file__).read_bytes())


def evaluate(actual, public, state):
    q = actual.predict(public, state)["q"]
    return int(np.argmax(np.where(CTX.legal(public, state), q, -np.inf)))


def cache_forecasts(public, state):
    """Future mass is already computed in represent. Retain it until a new event."""
    t = state["tick"]
    mass = [None] * 7
    mass[t] = BASE.represent(public, state)[0] if t else CTX.deploy["prior_mass"](
        BASE.n_grid, public["prior_distance"])
    for i in range(t, 6):
        mass[i+1] = mass[i] @ BASE.tables[public["duration"][i], public["drive"][i]]
    return mass, [None if m is None else m @ BASE.mask for m in mass]


def cached_forward(public, state, cached, verify=False):
    mass, banks = cached
    t = state["tick"]
    bank = np.concatenate((banks[min(t+1, 6)], banks[min(t+2, 6)], banks[6]))
    pub = CTX.public_features(public, state)
    net = BASE.network
    x = np.concatenate([pub, mass[t], bank])
    h = np.tanh(net["w1"] @ x + net["b1"])
    out = net["w2"] @ h + net["b2"]
    p = float(BASE.sigmoid(out[3]))
    q = [0., *out[:3].tolist(), 1-2*p, 2*p-1]
    if verify:
        expected = BASE.predict(public, state)
        for left, right in ((mass[t], expected["mass"]), (bank, expected["bank"]), (q, expected["q"])):
            assert np.array_equal(np.asarray(left).view("u8"), np.asarray(right).view("u8"))
    return int(np.argmax(np.where(CTX.legal(public, state), q, -np.inf)))


def suffix(public, seed, mode, events, verify=False):
    """Compile actions through next observation boundary, committing no lookahead effects.

    The actor can compute a deterministic rollout locally. If a reading is due,
    replay every planned action in order and consume only its actual observation.
    Otherwise the rollout ends at a known terminal that can be returned now.
    """
    state = seed
    calls = forwards = 0
    precompute = mode in ("cached", "suffix_cached")
    collapse = mode.startswith("suffix")
    while True:
        retained = cache_forecasts(public, state) if precompute else None
        pending = 0
        while True:
            a = cached_forward(public, state, retained, verify) if precompute else evaluate(BASE, public, state)
            forwards += 1
            if a in g.TERMINAL:
                return a, calls+1+(0 if collapse else pending), forwards
            pending += 1
            due = CTX.due_request(public, state, a)
            if due is None:
                state = CTX.successor(public, state, a)
            else:
                state = CTX.successor(public, state, a, events[due])
                calls += pending
                break


def tree(public, seed, mode, events):
    """One exact baseline rollout tree per online request, with child reuse."""
    forwards = 0

    def build(state):
        nonlocal forwards
        a = evaluate(BASE, public, state)
        forwards += 1
        if a in g.TERMINAL:
            return state, a, {a}, []
        children = [build(z) for z in g.children(public, state, a)]
        return state, a, set().union(*(c[2] for c in children)), children

    node = build(seed)
    calls = 1
    while True:
        state, a, terminals, children = node
        if a in g.TERMINAL:
            return a, calls, forwards
        if len(terminals) == 1:
            if mode == "decoder_only":
                return next(iter(terminals)), calls, forwards
            b = evaluate(EDITED, public, state)
            forwards += 1
            if b in terminals:
                return b, calls, forwards
        if len(children) == 1:
            node = children[0]
        else:
            event = events[state["tick"]+1]
            node = children[0 if event.get("failure") else 1+event["observation"]]
        calls += 1


def run(method, public, events, verify=False):
    seed = CTX.initial(public)
    if method in ("guarded", "decoder_only"):
        return tree(public, seed, method, events)
    return suffix(public, seed, method, events, verify)


def prepare(record):
    """Check all possible observations. Draw one separate trace for measured time."""
    public, plans, counts = record
    result = {}
    events = {}
    oracle = CTX.Oracle(public, g.NOMINAL, MODEL["confusion"])
    rng = np.random.default_rng([61571412, int(public["id"].split("/")[-1])])
    state = CTX.initial(public)
    while True:
        a = plans["e6"][context.canonical(state)]
        if a in g.TERMINAL:
            break
        due = CTX.due_request(public, state, a)
        event = None
        if due is not None:
            t = due-1
            p = oracle.belief(state) @ oracle.transitions[t] @ oracle.emissions[t]
            fail = public["failure_probability"]
            outcome = int(rng.choice(3, p=[fail, *((1-fail)*p/p.sum())]))
            event = dict(failure=True, observation_tick=due) if outcome == 0 else dict(
                observation=outcome-1, observation_tick=due)
            events[due] = event
        state = CTX.successor(public, state, a, event)

    def walk(state, trace):
        key = context.canonical(state)
        a = plans["e6"][key]
        if a in g.TERMINAL:
            answer = {m: run(m, public, trace, True) for m in METHODS}
            assert all(v[0] == a for v in answer.values())
            assert answer["cached"] == answer["original"]
            assert answer["suffix_original"] == answer["suffix_cached"]
            assert answer["suffix_cached"][1] <= answer["original"][1]
            for method in ("guarded", "decoder_only"):
                s = CTX.initial(public)
                while True:
                    b = plans[method][context.canonical(s)]
                    if b in g.TERMINAL:
                        assert answer[method][:2] == (b, s["tick"]+1)
                        break
                    s = CTX.successor(public, s, b, trace.get(CTX.due_request(public, s, b)))
            result[key] = a
            return a
        nxt = g.children(public, state, a)
        targets = []
        for i,z in enumerate(nxt):
            child_trace = dict(trace)
            if len(nxt) == 3:
                due = z["tick"]
                child_trace[due] = (dict(failure=True, observation_tick=due)
                                    if i == 0 else dict(observation=i-1, observation_tick=due))
            targets.append(walk(z, child_trace))
        result[key] = targets[0] if len(nxt) == 1 and targets[0] in g.TERMINAL else a
        return result[key]

    walk(CTX.initial(public), {})
    # score() follows only selected paths. Extra dictionary entries are not reached.
    scored = g.score((public, dict(e6=plans["e6"], unguarded=result, deterministic=result,
                                    guarded=result, decoder_only=result), counts))[0]
    return (public, events), {k: scored[k, "guarded"] for k in ex.LAWS}


def main():
    public = worlds.sample(g.SEED, g.N, "guard")
    with ProcessPoolExecutor(3) as pool:
        plans = list(pool.map(g.plan, public, chunksize=12))
    seal = sha256()
    for p, actions, _ in plans:
        seal.update((context.canonical([p, actions])+"\n").encode())
    assert seal.hexdigest() == PRIOR["plan_sha256"]
    with ProcessPoolExecutor(3, initializer=g.eval_init) as pool:
        records = list(pool.map(prepare, plans, chunksize=12))
    ready = [r[0] for r in records]
    alt = {k: worlds.pool([r[1][k] for r in records], ex.ETA) for k in ex.LAWS}
    def one(label, sample):
        start = time.process_time_ns()
        actions = [run(label, p, obs) for p, obs in sample]
        cpu = time.process_time_ns()-start
        return cpu/len(sample)/1000, np.mean([a[2] for a in actions])
    for mode in METHODS:
        one(mode, ready[:32])
    observations = {m: [] for m in METHODS}
    rng = np.random.default_rng(12700133)
    for _ in range(REPEATS):
        for m in rng.permutation(METHODS):
            observations[str(m)].append(one(m, ready))
    costs = {}
    baseline_time = median(x[0] for x in observations["original"])
    baseline_forwards = observations["original"][0][1]
    for m in METHODS:
        times = [x[0] for x in observations[m]]
        elapsed = median(times)
        forwards = float(observations[m][0][1])
        entry = dict(cpu_us=times, median_us=elapsed, forwards=forwards,
                     relative_cpu=elapsed/baseline_time, per_law={})
        for k in ex.LAWS:
            metrics = (alt[k] if m.startswith("suffix") else
                       PRIOR["metrics"][k][m if m in ("guarded", "decoder_only") else "e6"])
            changes = {field: float(metrics[field])-PRIOR["metrics"][k]["e6"][field]
                       for field in ("calls", "mean", "pooled_CVaR95", "J")}
            entry["per_law"][k] = dict(delta=changes,
                max_extra_price_per_cpu_second=(changes["J"]*1e6/(elapsed-baseline_time)
                    if elapsed > baseline_time else None),
                max_extra_price_per_forward=(changes["J"]/(forwards-baseline_forwards)
                    if forwards > baseline_forwards else None))
        costs[m] = entry
    print(json.dumps(dict(methods=costs, worlds=g.N, repetitions=REPEATS,
                          paths=PRIOR["counts"]["paths"], plans=seal.hexdigest(),
                          source=ex.codec.pin(Path(__file__).read_bytes())),
                     indent=2, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
