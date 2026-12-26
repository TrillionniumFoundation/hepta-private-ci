"""Mandatory-service E6: bounded pooled CVaR optimum and causal replay.

All imported research sources are pinned; no mutation, re-fitting or downloading.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
from hashlib import sha256
from dataclasses import replace
from collections import Counter
from fractions import Fraction as F
import time
import json

HERE = Path(__file__).resolve().parent
RISK = HERE.parent / "risk_e6"
PINS = {"oracle.py":"d51c28fd46a1176db0c115a48a80023bc6cb5d9db07a2f54f0c338aa0516a5d8",
        "screen.py":"e609ea02aec88d8eb33d2e96b641d6c3cb28fcfd32a48694293133955b0e390c",
        "run.py":"4af85424c5f9867f7dafafc5eb4acfb89aa4ddcb3829cde3db7127ae9b014b62",
        "results.json":"163ea6f1c19ec84c8a19f601c8e247875c3e0b9c46bd6ddbc95a62b500e9a93e"}
if not __debug__:
    raise SystemExit("Keep assertions enabled")
for filename,pin in PINS.items():
    assert sha256((RISK/filename).read_bytes()).hexdigest()==pin
sys.path.insert(0,str(RISK))
import run as core
import screen
from oracle import ex, worlds, context, OWN, build, risk, bellman, Envelope
PRIOR = json.loads((RISK/"results.json").read_bytes())

# All candidate construction is based on public models. Only the dual-law
# reference may consult the nominal evaluation graph in its selection.
ACTIONS = ("e6","suffix","service","locked","eta_one","neutral")
ARMS = ACTIONS + ("single_screen","dual_reference")


def answer_graph(g, locked=False):
    """Remove STOP analytically. Breaking a posterior tie toward SUBMIT_0 is legal."""
    if locked:
        assert len(g.forced)==len(g.aug["keys"])
        assert set(g.forced)<={4,5}, "a STOP tie would invalidate the old H bound"
        return g
    return replace(g,forced=bytes(4 if 2*g.p[i]<=1 else 5 for i,c in g.aug["keys"]))


def prove_service(g, policy):
    """Every legal trajectory, even zero-weight branches, finishes by tick six."""
    assert len(policy)==len(g.tick)
    paths = [0]*len(policy)
    for n in reversed(range(len(policy))):
        i,c = g.aug["keys"][n]
        a = policy[n]
        assert a in (1,2,3,4,5) and g.law["masks"][i][a]
        assert 0<=g.tick[n]<=6
        if a in (4,5):
            paths[n] = 1
        else:
            edges = g.aug["edges"][n][a]
            assert edges and all(k>n and g.tick[k]==g.tick[n]+1 and paths[k]>=1 for p,k,f in edges)
            paths[n] = sum(paths[k] for p,k,f in edges)
    return paths[0]


def service_policy(g,eta,locked=False):
    graph = answer_graph(g,locked)
    policy,root = bellman(graph,eta,"fixed_terminal")
    assert prove_service(g,policy)>0
    pmf = g.score(policy)
    assert pmf["completion"]==1 and risk.support_value(pmf,eta)-eta/4==root
    return policy


def upper(panel):
    # Select the better terminal analytically, then apply the unchanged locked
    # solver. This represents every useful submit action for the all-action DP.
    graphs = [answer_graph(g) for g in panel]
    cert,actions,eta = core.upper_certificate(graphs,True)
    cert["complete_paths"] = sum(prove_service(g,a) for g,a in zip(panel,actions,strict=True))
    return cert,eta


def interval(cert):
    return F(cert["j_lower_trillionths"],10**12),F(cert["upper_exact"])


def gap(a,b):
    al,au = interval(a)
    bl,bu = interval(b)
    assert au>=bl
    return max(F(0),al-bu),au-bl


def decomposition(a,s,h):
    ab = gap(a,s)
    label = gap(s,h)
    total = gap(a,h)
    assert total[0]>0
    share = (ab[0]/total[1],ab[1]/total[0])
    return {k:list(map(str,z)) for k,z in (("abstention",ab),("label",label),
                                            ("total",total),("abstention_share",share))}


def make_choices(g,eta):
    assert set(g.baseline)<={1,2,3,4,5}
    locked = service_policy(g,eta,True)
    a = service_policy(g,eta)
    neutral = bellman(g,F(0),"neutral")[0]
    if 0 in neutral: # With no risk term, STOP can only be optimal on a terminal tie.
        neutral = bytes(4 if action==0 else action for action in neutral)
    choices = dict(e6=g.baseline,suffix=screen.deterministic_suffix(g),
                   service=a,locked=locked,eta_one=service_policy(g,F(1)),neutral=neutral)
    for act in choices.values():
        prove_service(g,act)
    return choices


def choose(models):
    approved = [key for key in ACTIONS if all(screen.valid(t["e6"],t[key]) for t in models)]
    def gain(key):
        return min(t[key]["mean"]-t["e6"]["mean"]-(t[key]["calls"]-t["e6"]["calls"])/100
                   for t in models)
    return max(approved,key=gain)


def infer(g,eta):
    t = time.process_time()
    actions = make_choices(g,eta)
    table = {key:g.score(act) for key,act in actions.items()}
    selection = choose([table])
    assert all(row["completion"]==1 for row in table.values())
    return actions,table,selection,time.process_time()-t


def summary(rows, law):
    results = {}
    pooled = {}
    for arm in ARMS:
        pmfs = [t[arm] for t in rows]
        assert all(o["completion"]==1 for o in pmfs)
        m = worlds.pool(pmfs, F(1))
        pooled[arm] = m
        base = pooled["e6"]
        budget = {k:(m[k]>=base[k] if k=="mean" else m[k]<=base[k])
                  for k in ("mean","pooled_CVaR95","calls")}
        failed = sum(not screen.valid(t["e6"],t[arm]) for t in rows)
        if arm in ("suffix","dual_reference") or (law=="learned" and arm=="single_screen"):
            assert failed==0 and all(budget.values())
        q = dict(metrics={k:float(m[k]) for k in core.METRICS},
                 delta={k:float(m[k]-base[k]) for k in core.METRICS},
                 completion=1,within=budget,stop_loss_violations=failed,
                 finite_cohort_pass=all(budget.values()) and m["J"]>base["J"])
        if arm in ("service","single_screen","suffix","dual_reference"):
            q["paired_percentile_95"] = core.bootstrap(
                [(t["e6"],t[arm]) for t in rows],29951841)
        results[arm] = q
    return results


def test_panel(task):
    name, public, eta, discovery = task
    start = time.process_time()
    public_sha = sha256(context.canonical(public).encode()).hexdigest()
    if discovery:
        ref = PRIOR["panels"][name]
        assert public_sha==ref["public_sha256"]
    t = time.process_time()
    observed = [build(p,OWN) for p in public]
    build_cpu = time.process_time()-t
    plans = [infer(g,eta) for g in observed]
    keys = [p[2] for p in plans]
    seals = {key:core.digest([row[0][key] for row in plans]) for key in ACTIONS}
    if discovery:
        assert seals["e6"]==ref["plans"]["e6"]
    seals["single_screen"] = core.digest([row[0][row[2]] for row in plans])
    # Construct privileged model only AFTER all publicly informed actions are fixed.
    truth = context.load_independent(ex.codec.decode(ex.E6)["nominal_raw"],31)
    external = [build(p,truth,False) for p in public]
    tables = {"learned":[],"nominal":[]}
    dual = []
    for obs,alt,(acts,table,chosen,cpu) in zip(observed,external,plans,strict=True):
        assert alt.binding==obs.binding
        alt.forced = obs.forced
        second = {key:alt.score(act) for key,act in acts.items()}
        robust = choose([table,second])
        dual.append(robust)
        for k,m in (("learned",table),("nominal",second)):
            tables[k].append(dict(m,single_screen=m[chosen],dual_reference=m[robust]))
    assert seals["single_screen"]==core.digest([row[0][row[2]] for row in plans])
    out = dict(worlds=len(public),public_sha256=public_sha,policy_sha256=seals,
               single_counts=dict(Counter(keys)),dual_counts=dict(Counter(dual)),
               public_graph_cpu_s=build_cpu,all_public_plans_cpu_s=sum(r[3] for r in plans))
    for law,graphs in (("learned",observed),("nominal",external)):
        result = summary(tables[law],law)
        if discovery:
            old = ref["laws"][law]
            service,_ = upper(graphs)
            # Replay the old fixed-terminal solution and check that it has always
            # submitted on every history. Only then can it stand for service H.
            h = old["restricted"]
            locked = [service_policy(g,F(h["eta"]),True) for g in graphs]
            assert core.digest(locked)==h["policy_sha256"]
            count = sum(prove_service(g,a) for g,a in zip(graphs,locked,strict=True))
            combined = worlds.pool([g.score(a) for g,a in zip(graphs,locked,strict=True)],F(h["eta"]))
            assert interval(h)[0] <= combined["J"] <= interval(h)[1]
            assert all(v["metrics"]["J"]<=interval(service)[1]+1e-14 for v in result.values())
            result["analysis"] = dict(service=service,locked_paths=count,
                decomposition=decomposition(old["full"],service,h))
        out[law] = result
    out["cpu_seconds"] = time.process_time()-start
    return out


def main():
    smoke = sys.argv[1:]==["--smoke"]
    fresh = sys.argv[1:]==["--fresh"]
    assert smoke or fresh or not sys.argv[1:]
    start = time.perf_counter()
    dev = worlds.sample(70583 if smoke else core.SEED0, 2 if smoke else core.DEV, "risk_dev")
    training = [build(p,OWN) for p in dev]
    cert,eta = upper(training)
    if fresh:
        prior = json.loads((HERE/"results.json").read_bytes())
        assert context.canonical(prior["development"]) == context.canonical(cert)
        assert prior["source"] == ex.codec.pin(Path(__file__).read_bytes())
    if fresh or smoke:
        test = worlds.sample(70423 if smoke else 82990781117, 3 if smoke else 64, "new_service")
        if fresh:
            sig = lambda p: context.canonical({k:p[k] for k in worlds.DOMAIN})
            old = {sig(p) for seed,n in [(core.SEED0,core.DEV),(core.SEED1,core.N),
                  (screen.SEED,screen.N),(70583,2),(70423,3),(ex.SEEDS["train"],64),
                  (ex.SEEDS["test"],256),(429513873211972864,1024),(6328802691181,1024)]
                  for p in worlds.sample(seed,n,"earlier")}
            assert not set(map(sig,test)).intersection(old)
    else:
        test = worlds.sample(core.SEED1,core.N,"risk_test")
    tasks = [("iid",test,eta,not fresh and not smoke),
             ("stress",list(map(core.stress,test)),eta,not fresh and not smoke)]
    with core.ProcessPoolExecutor(2) as pool:
        panels = dict(zip(("iid","stress"),pool.map(test_panel,tasks),strict=True))
    out = dict(smoke=smoke,fresh=fresh,source=ex.codec.pin(Path(__file__).read_bytes()),
               prior_pins=PINS,development=cert,frozen_eta=str(eta),panels=panels,
               seconds=time.perf_counter()-start)
    print(json.dumps(out,sort_keys=True,separators=(",",":"),allow_nan=False))


if __name__=="__main__":
    main()
