"""Interleaved CPU benchmark, after observing whole-batch host load variability."""
import cost as c
from cost import (g, CTX, BASE, MODEL, ex, np, time, json, Path, sha256,
                  ProcessPoolExecutor, worlds, context, median)

MODES = ("original", "guarded", "decoder_only", "suffix_cached", "incremental", "incremental_suffix")
ROUNDS = 7
BLOCK = 16
OLD = json.loads(Path(c.__file__).with_name("cost_metrics.json").read_text())
assert OLD["source"] == ex.codec.pin(Path(c.__file__).read_bytes())


def incremental(public, events, shorten, verify=False):
    """Reuse the predicted mass at observation time; update it only on success."""
    state = CTX.initial(public)
    pub = CTX.public_features(public, state)
    tick, calls, pending = 0, 0, 0
    masses = [None]*7
    masses[0] = CTX.deploy["prior_mass"](BASE.n_grid, public["prior_distance"])
    banks = [None]*7
    refresh = True
    net = BASE.network
    while True:
        if refresh:
            for i in range(tick, 6):
                masses[i+1] = masses[i] @ BASE.tables[public["duration"][i], public["drive"][i]]
            for i in range(tick, 7):
                banks[i] = masses[i] @ BASE.mask
            refresh = False
        pub[:9] = (tick/6, state["budget"]/3, state["elapsed"]/9, state["charges"],
                   float(state["broken"]), float(state["pending"] is not None),
                   (state["pending"]["due_tick"]-tick)/2 if state["pending"] else 0.,
                   state["last_symbol"], state["last_reliability"])
        bank = np.concatenate((banks[min(tick+1, 6)], banks[min(tick+2, 6)], banks[6]))
        x = np.concatenate((pub, masses[tick], bank))
        h = np.tanh(net["w1"] @ x+net["b1"])
        out = net["w2"] @ h+net["b2"]
        p = float(BASE.sigmoid(out[3]))
        q = [0., *out[:3].tolist(), 1-2*p, 2*p-1]
        if verify:
            ref = BASE.predict(public, state)
            for a,b in ((q,ref["q"]), (masses[tick],ref["mass"]), (bank,ref["bank"]),
                        (pub,CTX.public_features(public, state))):
                assert np.array_equal(np.asarray(a).view("u8"),np.asarray(b).view("u8"))
        choice = int(np.argmax(np.where(CTX.legal(public,state), q, -np.inf)))
        if choice in g.TERMINAL:
            return choice, 1+calls+(0 if shorten else pending), 1+tick
        pending += 1
        due = CTX.due_request(public, state, choice)
        tick += 1
        event = events[due] if due is not None else None
        state = CTX.successor(public, state, choice, event)
        if due is not None:
            calls += pending
            pending = 0
            if not event.get("failure"):
                r = public["reliability"][due-1]
                y = event["observation"]
                law = (np.array([[r,1-r],[1-r,r]]) @ BASE.confusion)[
                    (np.asarray(BASE.artifact["coordinates"]) > 0).astype(int)]
                masses[tick] *= law[:,y]
                masses[tick] /= masses[tick].sum()
                refresh = True


def prepare(record):
    public, plans, _ = record
    oracle = CTX.Oracle(public,g.NOMINAL,MODEL["confusion"])
    rng = np.random.default_rng([61571412,int(public["id"].split("/")[-1])])
    events = {}
    def walk(state, trace, selected):
        a = plans["e6"][context.canonical(state)]
        if a in g.TERMINAL:
            ordinary = incremental(public,trace,False,True)
            fast = incremental(public,trace,True)
            assert ordinary == (a, state["tick"]+1, state["tick"]+1)
            assert fast == c.run("suffix_original",public,trace)
            if selected:
                events.update(trace)
            return 1
        nxt = g.children(public,state,a)
        if len(nxt) == 1:
            return walk(nxt[0], trace, selected)
        t = state["tick"]
        chosen = -1
        if selected:
            p = oracle.belief(state) @ oracle.transitions[t] @ oracle.emissions[t]
            f = public["failure_probability"]
            chosen = int(rng.choice(3,p=[f,*((1-f)*p/p.sum())]))
        paths = 0
        for i,z in enumerate(nxt):
            action = dict(failure=True, observation_tick=t+1) if not i else dict(
                observation=i-1, observation_tick=t+1)
            paths += walk(z, {**trace, t+1:action}, selected and i == chosen)
        return paths
    total = walk(CTX.initial(public),{},True)
    return public,events,total


def benchmark(method, records):
    start = time.process_time_ns()
    if method in ("incremental","incremental_suffix"):
        reports = [incremental(p,e,method=="incremental_suffix") for p,e,_ in records]
    else:
        reports = [c.run(method,p,e) for p,e,_ in records]
    us = (time.process_time_ns()-start)/len(records)/1000
    return us, sum(r[2] for r in reports)


def main():
    trial = worlds.sample(g.SEED,g.N,"guard")
    with ProcessPoolExecutor(3) as pool:
        plans = list(pool.map(g.plan, trial, chunksize=16))
    seal = sha256()
    for p,actions,_ in plans:
        seal.update((context.canonical([p,actions])+"\n").encode())
    assert seal.hexdigest() == OLD["plans"]
    with ProcessPoolExecutor(3, initializer=g.eval_init) as pool:
        prepared = list(pool.map(prepare,plans,chunksize=16))
    paths = sum(r[2] for r in prepared)
    assert paths == OLD["paths"]
    for m in MODES:
        benchmark(m,prepared[:32])
    rng = np.random.default_rng(3103914)
    seconds = {m:np.zeros((ROUNDS,g.N//BLOCK)) for m in MODES}
    calls = {m:0 for m in MODES}
    for j in range(ROUNDS):
        rng.shuffle(prepared)
        for i in range(g.N//BLOCK):
            sample = prepared[i*BLOCK:(i+1)*BLOCK]
            for m in rng.permutation(MODES):
                seconds[m][j,i], count = benchmark(m,sample)
                calls[m] += count
    table = {}
    for m in MODES:
        times = seconds[m].mean(axis=1)
        delta = seconds[m]-seconds["original"]
        extra = median(delta.mean(axis=1))
        target = ("suffix_cached" if m == "incremental_suffix" else
                  "original" if m == "incremental" else m)
        prev = OLD["methods"][target]
        assert calls[m]/(ROUNDS*g.N) == prev["forwards"]
        gain = prev["per_law"]["independent"]["delta"]["J"]
        table[m] = dict(cpu_us=times.tolist(), median_us=median(times), delta_j=gain,
                        median_delta_us=extra, forwards=prev["forwards"],
                        block_faster_fraction=float((delta < 0).mean()),
                        paired_round_delta_us=delta.mean(axis=1).tolist(),
                        break_even_per_cpu_second=1e6*gain/extra if extra > 0 else None)
    print(json.dumps(dict(rounds=ROUNDS, block=BLOCK, worlds=g.N, paths=paths,
                          plans=seal.hexdigest(), results=table,
                          source=ex.codec.pin(Path(__file__).read_bytes())),
                     sort_keys=True, indent=2, allow_nan=False))


if __name__=="__main__":
    main()
