"""Post-discovery design. Fresh worlds for a stop-loss guard with hard budgets."""
import sys
sys.dont_write_bytecode = True
import run
from run import (OWN, BASE, F, Counter, ex, np, context, worlds, build, bellman, sha256,
                 json, metrics, bootstrap, Path, stress, ProcessPoolExecutor)
from collections import defaultdict
from fractions import Fraction
import time

N = 96
SEED = 638974038416
ARMS = ("e6","stop","suffix","eta0","eta1","neutral","forced")
LAWS = ("learned","nominal")


def valid(base, alt):
    """Exact integrated-loss dominance. Check every breakpoint of both PMFs."""
    if alt["calls"] > base["calls"] or alt["mean"] < base["mean"]:
        return False
    # Walk loss support from the upper tail. H(v) is candidate minus original.
    weighted = defaultdict(F)
    for r,p in alt["payoff"].items():
        weighted[-r] += p
    for r,p in base["payoff"].items():
        weighted[-r] -= p
    slope = area = F(0)
    last = None
    for loss in sorted(weighted,reverse=True):
        if last is not None:
            area += (last-loss)*slope
            if area > 0:
                return False
        slope += weighted[loss]
        last = loss
    assert slope==0 and area==base["mean"]-alt["mean"]
    return True


def deterministic_suffix(g):
    """Skip only paths without another observation boundary before termination."""
    a = bytearray(g.baseline)
    for n in reversed(range(len(a))):
        if a[n] in (1,2,3):
            es = g.aug["edges"][n][a[n]]
            if len(es)==1 and a[es[0][1]] in (0,4,5):
                a[n] = a[es[0][1]]
    return bytes(a)


def choose(scores):
    # No hidden transition law here. Every law in scores is explicitly granted.
    approved = [name for name in ARMS if all(valid(table["e6"],table[name]) for table in scores)]
    def gain(name):
        return min(t[name]["mean"]-t["e6"]["mean"]-(t[name]["calls"]-t["e6"]["calls"])/100
                   for t in scores)
    # Frozen preference order. Baseline wins ties.
    return max(approved,key=gain)


def init():
    global EVAL
    EVAL = context.load_independent(ex.codec.decode(ex.E6)["nominal_raw"],31)


def evaluate(public):
    start = time.process_time()
    g = build(public,OWN)
    policy = dict(e6=g.baseline,stop=bytes(len(g.tick)),suffix=deterministic_suffix(g),
                  eta0=bellman(g,F(0))[0],eta1=bellman(g,F(1))[0],
                  neutral=bellman(g,F(0),"neutral")[0],
                  forced=bellman(g,F(0),"fixed_terminal")[0])
    assert set(policy)==set(ARMS)
    own = {k:g.score(v) for k,v in policy.items()}
    assert valid(own["e6"],own["suffix"])
    chosen = choose([own])
    frozen = sha256(policy[chosen]).hexdigest()
    # Only evaluator and EXPLICIT privileged comparison know nominal coordinates.
    other = build(public,EVAL,False)
    assert other.binding == g.binding
    alt = {k:other.score(v) for k,v in policy.items()}
    assert valid(alt["e6"],alt["suffix"])
    privileged = choose([own,alt])
    assert frozen == sha256(policy[chosen]).hexdigest()
    records = {}
    for label, table in zip(LAWS,(own,alt)):
        table.update(causal=table[chosen],privileged=table[privileged])
        assert valid(table["e6"],table["privileged"])
        assert label!="learned" or valid(table["e6"],table["causal"])
        records[label] = table
    return dict(causal=chosen,privileged=privileged,sha=frozen,records=records,
                cpu_s=time.process_time()-start)


def summarize(rows):
    result = {kind:dict(Counter(r[kind] for r in rows)) for kind in ("causal","privileged")}
    for law in LAWS:
        tables = [r["records"][law] for r in rows]
        result[law] = {}
        for arm in (*ARMS,"causal","privileged"):
            pp = [t[arm] for t in tables]
            q = metrics(pp,F(0))
            q.update(worlds_violating_guard=sum(not valid(t["e6"],t[arm]) for t in tables),
                     completion_rate=float(sum(p["completion"] for p in pp)/len(pp)))
            if arm in ("causal","privileged","suffix"):
                base = result[law]["e6"]
                q["delta"] = {key:q[key]-base[key] for key in run.METRICS}
                q["paired_95"] = bootstrap([(t["e6"],t[arm]) for t in tables],1450981)
                if arm!="causal" or law=="learned":
                    assert (q["mean"]>=base["mean"] and q["calls"]<=base["calls"]
                            and q["pooled_CVaR95"]<=base["pooled_CVaR95"] and q["J"]>=base["J"])
            result[law][arm] = q
    result["policy_sha256"] = sha256("".join(r["sha"] for r in rows).encode()).hexdigest()
    result["total_cpu_s"] = sum(r["cpu_s"] for r in rows)
    return result


def examples():
    def dist(x):
        return dict(mean=sum(r*p for r,p in x.items()),calls=F(1),payoff=x)
    high = dist({F(-1):F(1,2),F(1):F(1,2)})
    safe = dist({F(0):F(1)})
    assert valid(high,safe)
    assert not valid(safe,high)
    assert not valid(safe,dict(safe,calls=F(2)))
    assert valid(high,high)
    assert not valid(safe,dist({F(-1):F(1,4),F(1):F(3,4)}))


def main():
    examples()
    smoke = sys.argv[1:]==["--smoke"]
    assert smoke or not sys.argv[1:]
    public = worlds.sample(62584 if smoke else SEED,3 if smoke else N,"risk_confirm")
    previous = {(context.canonical({k:p[k] for k in worlds.DOMAIN})) for seed,count in
                ((run.SEED0,run.DEV),(run.SEED1,run.N),(7131,4),(7143,2),(8324,3),
                 (ex.SEEDS["train"],64),(ex.SEEDS["test"],256),(429513873211972864,1024),
                 (6328802691181,1024),(62584,3)) for p in worlds.sample(seed,count,"earlier")}
    if not smoke:
        assert not previous.intersection(context.canonical({k:p[k] for k in worlds.DOMAIN}) for p in public)
    result = dict(source=ex.codec.pin(Path(__file__).read_bytes()),smoke=smoke,
                  pairs=len(public),seed=62584 if smoke else SEED)
    with ProcessPoolExecutor(3,initializer=init) as pool:
        for key,panel in (("iid",public),("stress",list(map(stress,public)))):
            result[key] = summarize(list(pool.map(evaluate,panel)))
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
