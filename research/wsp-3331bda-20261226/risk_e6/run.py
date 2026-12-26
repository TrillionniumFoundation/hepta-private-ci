"""One predeclared synthetic experiment. No external service or mutable checkpoint."""
import sys
sys.dont_write_bytecode = True
from oracle import (ex, np, F, Counter, sha256, S, CTX, BASE, MODEL, OWN, context, worlds, risk,
                    Envelope, bellman, verify, build, Path)
import json
import time
from concurrent.futures import ProcessPoolExecutor

DEV, N = 16,64
SEED0,SEED1 = 8425502336,7349261577
ARMS = ("e6","analytic_only","analytic_shift","forced_terminal",
        "no_fees","neutral","fixed_one","frozen")
METRICS = ("mean","pooled_CVaR95","calls","J")
TOL = F(1,1000000)
LIMIT = 384


def metrics(pp,eta):
    result = worlds.pool(pp,eta)
    return {k:float(result[k]) for k in METRICS}


def upper_certificate(panel, fixed=False):
    env = Envelope(panel, fixed)
    eta,upper,cells = env.search(TOL,LIMIT)
    policies,pmfs,root = [],[],F(0)
    for g in panel:
        a,val = bellman(g,eta,"fixed_terminal" if fixed else "full")
        policies.append(a)
        q = g.score(a)
        assert risk.support_value(q,eta)-eta/4 == val
        if fixed:
            assert all(x in (1,2,3) or x==y for x,y in zip(a,g.forced,strict=True))
        pmfs.append(q)
        root += val
    pooled = worlds.pool(pmfs,eta)
    lower = pooled["J"]
    assert root/len(panel) == pooled["F_eta"] <= lower <= upper
    # Truncate the exact achieved value downward, preserving a literal decimal LB.
    units = 10**12
    lo = (lower.numerator*units)//lower.denominator
    gap = upper-F(lo,units)
    return dict(eta=str(eta),j_lower_trillionths=lo,upper_exact=str(upper),
                gap_upper_exact=str(gap),gap_upper=float(gap),metrics=metrics(pmfs,eta),
                cells=cells,bound_denominator=env.denom,policy_sha256=digest(policies),
                n_intervals=len(cells)),policies,eta


def digest(policies):
    h = sha256()
    for actions in policies:
        h.update(len(actions).to_bytes(8,"little")+actions)
    return h.hexdigest()


def plans(g,eta):
    fixed,v = bellman(g,eta)
    # Against the original pinned policy implementation and the exact path PMF.
    verify(g,eta,fixed,v)
    pred = dict(e6=g.baseline,analytic_only=g.belief,analytic_shift=g.shifted,
                frozen=fixed,fixed_one=fixed if eta==1 else bellman(g,F(1))[0])
    for name in ("fixed_terminal","no_fees","neutral"):
        a,val = bellman(g,eta,name)
        pred["forced_terminal" if name=="fixed_terminal" else name] = a
        if name=="fixed_terminal":
            assert val<=v
    return pred


def bootstrap(pairs,seed):
    # Exploratory percentile intervals, order-statistic CVaR on each pooled resample.
    sample = np.random.default_rng(seed)
    n = len(pairs)
    W = sample.multinomial(n,[1/n]*n,size=4096)/n
    def estimates(pmfs):
        rewards = sorted({k for row in pmfs for k in row["payoff"]})
        r = np.asarray(rewards,dtype=float)
        index = {z:i for i,z in enumerate(rewards)}
        probs = np.zeros((n,len(r)))
        for i,row in enumerate(pmfs):
            for z,p in row["payoff"].items():
                probs[i,index[z]] = float(p)
        calls = np.asarray([float(p["calls"]) for p in pmfs])
        def compute(w):
            mix = w @ probs
            mean,cost = mix @ r,w @ calls
            tail = -20*(np.minimum(mix,np.maximum(0,.05-(np.cumsum(mix,axis=1)-mix))) @ r)
            return np.column_stack((mean,tail,cost,mean-.25*tail-.01*cost))
        reference = metrics(pmfs,F(1))
        assert np.max(abs(compute(np.full((1,n),1/n))[0]-np.array([reference[k] for k in METRICS])))<1e-10
        return np.concatenate([compute(v) for v in np.array_split(W,16)])
    base,new = (estimates(p) for p in zip(*pairs))
    return dict(zip(METRICS,np.quantile(new-base,[.025,.975],axis=0).T.tolist()))


def panel_audit(graphs):
    return dict(worlds=len(graphs),physical=sum(g.law["n"] for g in graphs),
                augmented=sum(len(g.tick) for g in graphs),
                max_row_renormalization=max(g.raw_error for g in graphs),
                bank7_max_error=max(g.max_posterior_bank_error for g in graphs),
                multiple_fee_aliases=sum(g.aug["audit"]["physical_states_with_multiple_fees"]
                                       for g in graphs))


def test_panel(public,eta):
    t = time.process_time()
    graphs = [build(p,OWN) for p in public]
    policies = [plans(g,eta) for g in graphs]
    seals = {name:digest([p[name] for p in policies]) for name in ARMS}
    public_sha = sha256(context.canonical(public).encode()).hexdigest()
    # Transfer only the already chosen action bytes. Test law cannot change plans.
    out = dict(public_sha256=public_sha,plans=seals,laws={})
    for name in ("learned","nominal"):
        if name=="nominal":
            nominal = context.load_independent(ex.codec.decode(ex.E6)["nominal_raw"],31)
            reloaded = [build(p,nominal,False) for p in public]
            for old,new in zip(graphs,reloaded,strict=True):
                assert old.binding == new.binding
                new.forced = old.forced
                assert old.aug["keys"] == new.aug["keys"]
            graphs = reloaded
        score = {arm:[g.score(a[arm]) for g,a in zip(graphs,policies,strict=True)] for arm in ARMS}
        table = {key:metrics(value,eta) for key,value in score.items()}
        bounds,_,_ = upper_certificate(graphs,False)
        narrow,_,_ = upper_certificate(graphs,True)
        for key,value in score.items():
            assert worlds.pool(value,eta)["J"] <= F(bounds["upper_exact"])
        for key in ("e6","forced_terminal"):
            assert worlds.pool(score[key],eta)["J"] <= F(narrow["upper_exact"])
        upper = F(bounds["upper_exact"])
        lower = F(bounds["j_lower_trillionths"],10**12)
        known = worlds.pool(score["e6"],eta)["J"]
        realized = worlds.pool(score["frozen"],eta)["J"]
        compare = dict(delta={k:table["frozen"][k]-table["e6"][k] for k in METRICS},
                       paired_percentile_95=bootstrap(list(zip(score["e6"],score["frozen"])),98839001),
                       oracle_above_e6=[float(lower-known),float(upper-known)],
                       oracle_above_frozen=[float(lower-realized),float(upper-realized)])
        out["laws"][name] = dict(table=table,full=bounds,restricted=narrow,audit=panel_audit(graphs),
                                     comparison=compare)
    assert seals == {name:digest([p[name] for p in policies]) for name in ARMS}
    out["process_cpu_s"] = time.process_time()-t
    return out


def stress(p):
    return dict(p,failure_probability=.4,latency_price=.03,repair_price=.1,
                read_price=[v*1.5 for v in p["read_price"]],read_delay=[2]*6)


def main():
    smoke = sys.argv[1:] == ["--smoke"]
    assert smoke or not sys.argv[1:]
    t = time.perf_counter()
    dev = worlds.sample(7143 if smoke else SEED0,2 if smoke else DEV,"risk_dev")
    dev_graphs = [build(p,OWN) for p in dev]
    frozen,_,eta = upper_certificate(dev_graphs)
    test = worlds.sample(8324 if smoke else SEED1,3 if smoke else N,"risk_test")
    sig = lambda p:context.canonical({k:p[k] for k in worlds.DOMAIN})
    cross = [sig(p) for p in dev+test]
    assert len(set(cross))==len(cross)
    if not smoke:
        former = {sig(p) for seed,n in ((7131,4),(7143,2),(8324,3),(ex.SEEDS["train"],64),
                  (ex.SEEDS["test"],256),(429513873211972864,1024),(6328802691181,1024))
                  for p in worlds.sample(seed,n,"earlier")}
        assert not set(cross).intersection(former)
    with ProcessPoolExecutor(2) as pool:
        arms = list(pool.map(test_panel,[test,[stress(p) for p in test]],[eta,eta]))
    src = {name:ex.codec.pin(Path(__file__).with_name(name).read_bytes()) for name in
           ["oracle.py","run.py","tests.py"]}
    out = dict(smoke=smoke,development=frozen,dev_audit=panel_audit(dev_graphs),
               frozen_eta=str(eta),panels=dict(zip(["iid","stress"],arms)),
               elapsed_s=time.perf_counter()-t,source=src,e6=ex.codec.pin(ex.E6),
               version=[sys.version.split()[0],np.__version__],lattice=S,
               nominal_access="evaluation and privileged bounds only",selection=False)
    print(json.dumps(out,sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
