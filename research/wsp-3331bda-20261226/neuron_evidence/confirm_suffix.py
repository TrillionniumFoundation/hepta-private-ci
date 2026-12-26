"""New paired IID/stress replay, frozen incremental_suffix and original E6 only."""
import interleaved as b
from interleaved import (g, c, ex, json, Path, sha256, CTX, MODEL,
                         context, worlds, ProcessPoolExecutor, np, median)
from fractions import Fraction as F
from collections import defaultdict

N = 1024
SEED = 6328802691181
ROUNDS = 5
BLOCK = 16
PROBE = json.loads(Path(b.__file__).with_name("interleaved_metrics.json").read_text())
assert PROBE["source"] == ex.codec.pin(Path(b.__file__).read_bytes())


def stress(public):
    """Sensor failures and read costs outside training, unchanged deadline/laws."""
    return dict(public, failure_probability=.40, latency_price=.03, repair_price=.10,
                read_price=[1.5*v for v in public["read_price"]], read_delay=[2]*6)


def paired(public):
    def one(p):
        plan = g.plan(p)
        timed = b.prepare(plan)
        assert p == timed[0]
        output = {}
        for law, obj in zip(ex.LAWS, (ex.OWN,g.NOMINAL)):
            oracle = CTX.Oracle(p, obj, MODEL["confusion"])
            distributions = [defaultdict(F),defaultdict(F)]
            counts = [F(0),F(0)]

            def walk(state, trace, prob, fees):
                a = plan[1]["e6"][context.canonical(state)]
                if a in g.TERMINAL:
                    y = F(oracle.posterior(state))
                    answer, shortened, forwards = b.incremental(p, trace, True)
                    assert answer == a and forwards == len(fees)
                    assert shortened == 1 + max(trace, default=0)
                    for i, length in enumerate((len(fees),shortened)):
                        charge = fees[length-1]
                        assert charge <= fees[-1]
                        counts[i] += prob * length
                        if a == 0:
                            distributions[i][-charge] += prob
                        else:
                            right = y if a == 5 else 1-y
                            distributions[i][1-charge] += prob*right
                            distributions[i][-1-charge] += prob*(1-right)
                    return
                nxt = g.children(p,state,a)
                weights = [F(1)]
                if len(nxt) > 1:
                    t = state["tick"]
                    pred = oracle.belief(state) @ oracle.transitions[t] @ oracle.emissions[t]
                    fail = p["failure_probability"]
                    raw = [F(fail)] + [F(float((1-fail)*v)) for v in pred]
                    weights = [v/sum(raw) for v in raw]
                for i,(z,mass) in enumerate(zip(nxt,weights,strict=True)):
                    remaining = trace
                    if len(nxt)>1:
                        due = z["tick"]
                        event = (dict(failure=True,observation_tick=due) if i == 0
                                 else dict(observation=i-1,observation_tick=due))
                        remaining = {**trace, due:event}
                    walk(z, remaining, prob*mass, fees+[fees[-1]+F(z["charges"]-state["charges"])])

            walk(CTX.initial(p), {}, F(1), [F(0)])
            assert all(sum(row.values()) == 1 for row in distributions)
            excess = F(0)
            for reward in sorted(set(distributions[0]) | set(distributions[1])):
                excess += distributions[1].get(reward,0) - distributions[0].get(reward,0)
                assert excess <= 0
            assert excess == 0 and counts[0] >= counts[1]
            output[law] = [dict(payoff=dict(d),calls=k) for d,k in zip(distributions,counts)]
        return output, plan[2]["paths"], timed
    return one(public), one(stress(public))


def run():
    trial = worlds.sample(SEED,N,"increment-check")
    old = {context.canonical({k:p[k] for k in worlds.DOMAIN})
           for seed,count in ((ex.SEEDS["train"],64),(ex.SEEDS["test"],256),(g.SEED,g.N),
                              (412,2),(847,3),(16981,8))
           for p in worlds.sample(seed,count,"old")}
    assert not old.intersection({context.canonical({k:p[k] for k in worlds.DOMAIN}) for p in trial})
    with ProcessPoolExecutor(3,initializer=g.eval_init) as pool:
        grouped = list(pool.map(paired, trial, chunksize=16))
    rng = np.random.default_rng(425133259)
    result = {}
    for index,name in enumerate(("iid","sensor_stress")):
        rows = [pair[index] for pair in grouped]
        section = dict(paths=sum(p[1] for p in rows),quality={})
        for law in ex.LAWS:
            before,after = (worlds.pool([p[0][law][i] for p in rows],ex.ETA) for i in range(2))
            changes = {k:float(after[k]-before[k]) for k in ("J","mean","calls","pooled_CVaR95")}
            section["quality"][law] = dict(delta=changes,
                baseline={k:float(before[k]) for k in changes},
                fewer_calls=sum(p[0][law][1]["calls"] < p[0][law][0]["calls"] for p in rows))
        ready = [p[2] for p in rows]
        modes = ("original","incremental_suffix")
        metrics = {m:np.zeros((ROUNDS,N//BLOCK)) for m in modes}
        for mode in modes:
            b.benchmark(mode,ready[:32])
        for i in range(ROUNDS):
            rng.shuffle(ready)
            for k in range(N//BLOCK):
                block = ready[k*BLOCK:(k+1)*BLOCK]
                for mode in rng.permutation(modes):
                    metrics[mode][i,k] = b.benchmark(mode,block)[0]
        section["cpu_us"] = {m:metrics[m].mean(axis=1).tolist() for m in modes}
        section["median_us"] = {m:median(section["cpu_us"][m]) for m in modes}
        section["block_faster_fraction"] = float((metrics[modes[0]]>metrics[modes[1]]).mean())
        result[name] = section
    print(json.dumps(dict(source=ex.codec.pin(Path(__file__).read_bytes()),
                          seed=SEED, pairs=N, rounds=ROUNDS, block=BLOCK,
                          e6=ex.codec.pin(ex.E6), results=result),
                     sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    run()
