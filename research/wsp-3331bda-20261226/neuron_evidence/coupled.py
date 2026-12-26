"""Replay the frozen guarded plan under one shared label per baseline path.

The original guard.py deliberately evaluates conditional probabilities anew at
each method's own stopping time. This cross-check uses the same underlying
terminal-label draw on every stopped prefix, retaining all observation outcomes.
"""
from __future__ import annotations

import guard as g
from guard import (ex, CTX, OWN, MODEL, E6, F, codec, context, worlds, json, Path,
                   sha256, ProcessPoolExecutor, defaultdict, Counter)

PRIMARY = json.loads(Path(__file__).with_name("guard_metrics.json").read_text())
assert PRIMARY["source"] == codec.pin(Path(g.__file__).read_bytes())
assert PRIMARY["seed"] == g.SEED and PRIMARY["test"] == g.N
assert not PRIMARY["smoke"]
assert PRIMARY["receipt"]["edited"] == codec.pin(g.CANDIDATE)
LABELS = ("e6", "deterministic", "guarded", "decoder_only")


def evaluate(record):
    public, plans, _ = record
    nominal = context.load_independent(codec.decode(E6)["nominal_raw"], 31)
    output = {}
    for name, obj in zip(ex.LAWS, (OWN, nominal)):
        oracle = CTX.Oracle(public, obj, MODEL["confusion"])
        pmf = {l: defaultdict(F) for l in LABELS}
        calls = {l: F(0) for l in LABELS}

        def visit(state, prob, paid, prefixes):
            key = context.canonical(state)
            prefixes = dict(prefixes)
            action = plans["e6"][key]
            for label in LABELS:
                if label in prefixes:
                    continue
                a = plans[label][key]
                if a in g.TERMINAL:
                    prefixes[label] = a, state["tick"]+1, paid
                else:
                    assert a == action
            if action in g.TERMINAL:
                p = F(oracle.posterior(state))
                for label in LABELS:
                    chosen, count, fee = prefixes[label]
                    assert chosen == action and count <= state["tick"]+1 and fee <= paid
                    calls[label] += prob * count
                    for y, weight in ((0, 1-p), (1, p)):
                        value = 0 if action == 0 else 1 if y == action-4 else -1
                        pmf[label][value-fee] += weight*prob
                return
            edges = g.children(public, state, action)
            w = [F(1)]
            if len(edges) > 1:
                tick = state["tick"]
                predictive = oracle.belief(state) @ oracle.transitions[tick] @ oracle.emissions[tick]
                f = public["failure_probability"]
                w = [F(f)] + [F(float((1-f)*u)) for u in predictive]
                w = [u/sum(w) for u in w]
            for child, mass in zip(edges, w, strict=True):
                if mass:
                    visit(child, prob*mass, paid+F(child["charges"]-state["charges"]), prefixes)

        visit(CTX.initial(public), F(1), F(0), {})
        for l in LABELS:
            assert sum(pmf[l].values()) == 1 and 1 <= calls[l] <= calls["e6"]
            diff = F(0)
            for reward in sorted(set(pmf[l]) | set(pmf["e6"])):
                diff += pmf[l].get(reward, 0) - pmf["e6"].get(reward, 0)
                assert diff <= 0
            assert diff == 0
            output[name, l] = dict(payoff=dict(pmf[l]), calls=calls[l])
    return output


def main():
    public = worlds.sample(g.SEED, g.N, "guard")
    with ProcessPoolExecutor(3) as pool:
        plans = list(pool.map(g.plan, public, chunksize=12))
    check = sha256()
    for p, actions, _ in plans:
        check.update((context.canonical([p, actions])+"\n").encode())
    assert check.hexdigest() == PRIMARY["plan_sha256"]
    with ProcessPoolExecutor(3) as pool:
        out = list(pool.map(evaluate, plans, chunksize=12))
    results = {}
    maxima = Counter()
    successes = 0
    for row in out:
        ok = True
        for name in ex.LAWS:
            b, v = row[name, "e6"], row[name, "guarded"]
            mean = lambda dist: sum(r*p for r,p in dist["payoff"].items())
            ok &= mean(v)-mean(b) >= F(1, 200) and b["calls"]-v["calls"] >= F(1, 2)
        successes += int(ok)
    bound = float(g.beta.ppf(.05, successes, g.N-successes+1)) if successes else 0.
    for name in ex.LAWS:
        results[name] = {}
        for l in LABELS:
            metrics = worlds.pool([row[name,l] for row in out], ex.ETA)
            if l == "e6":
                baseline = metrics
            assert metrics["J"] >= baseline["J"] and metrics["calls"] <= baseline["calls"]
            assert metrics["mean"] >= baseline["mean"]
            assert metrics["pooled_CVaR95"] <= baseline["pooled_CVaR95"]
            fields = ("J", "mean", "pooled_CVaR95", "calls")
            results[name][l] = {k: float(metrics[k]-baseline[k]) for k in fields}
            for k in fields:
                err = abs(float(metrics[k])-PRIMARY["metrics"][name][l][k])
                maxima[k] = max(maxima[k], err)
    print(json.dumps(dict(policy_sha256=check.hexdigest(), worlds=g.N, laws=ex.LAWS,
                          source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                          exact_world_law_cdf_checks=g.N*len(ex.LAWS)*len(LABELS),
                          changes=results, max_abs_pooled_metric_difference=maxima,
                          successes=successes, paired_event_lower95=bound,
                          coupled_J_lower95_if_iid=bound*.01),
                     sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
