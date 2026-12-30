"""Frozen physical readback plus independently evaluated stochastic extension."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
if __package__:
    from . import g4_risk as g, joint_clock_eval as j
else:
    import g4_risk as g
    from tools.hcsn.grounded_stem_20261230 import joint_clock_eval as j

HERE = Path(__file__).resolve().parent
PARENT = "506d8f9218efd8e98571dd6ee38a2acebc2ab8445e6be0fb05eaaafef72baae7"
N = 32768


def digest(x):
    return sha256(x).hexdigest()


def lock():
    top = HERE/"G4_RISK_FROZEN.sha256"
    for row in top.read_text().splitlines():
        h, f = row.split()
        source = HERE/f if (HERE/f).is_file() else j.HERE/f
        g.check(digest(source.read_bytes()) == h, "source changed " + f)
    return dict(top=digest(top.read_bytes()), joint=j.lock())


def source(weights):
    # No simulated components in this function.
    pin, _ = j.inputs(weights)
    previous = json.loads((j.HERE/"joint_results.json").read_bytes())["input"]
    g.check(pin["parent"] == previous["parent"] == PARENT and
            pin["indices"] == previous["indices"] == [0,4,110], "wrong G4 input")
    delta = float(np.max(abs(np.array(pin["drives"])-previous["drives"])))
    g.check(delta < 1e-12, "three input readback")
    field = j.a.Field(weights)
    data = json.loads((j.HERE/"alias_results.json").read_bytes())["training"][-1]
    rec = field.install(data["weights"]["row_ids"])
    g.check(rec["full_sha256"] == PARENT and field.cfg.layers == 24, "G4 build")
    x = field.inputs.astype(float) @ field.P.T
    norm = x / np.sqrt((x*x).mean(axis=1,keepdims=True)+field.cfg.rms_eps)
    pre = norm @ field.w[j.a.DRIVE][j.a.SRC].astype(float).T
    g.check(max(abs(pre[0,pin["indices"]]-pin["drives"])) < 1e-12, "physical projection")
    u,v,w = pin["drives"]
    eligible = [int(i) for i in range(data["names"]) if not field.hits[0,i]
                and min(abs(pre[0,i]-v),abs(pre[0,i]-w)) > .001]
    g.check(eligible, "no distinct midpoint")
    m = min(eligible, key=lambda i:(abs(pre[0,i]-(v+w)/2),i))
    slots = [0,4,110,m]
    pool = sorted(set(map(int, field.positions[:data["names"]])) -
                  set(map(int, field.positions[slots])))
    g.check(len(pool) >= 8, "need eight other representatives")
    plans = dict(one=[0], repeat=[0]*8, reverse=[4]*4+[0]*4,
                 switch=[0,4,110,m,4,0,m,110],
                 transfer=[pool[i*len(pool)//8] for i in range(8)])
    observed = {}
    payloads = {}
    for name, inputs in plans.items():
        events = field.inputs[inputs]
        drives = pre[inputs][:,slots]
        direct = j.r.flow(drives[None],np.zeros_like(drives[None]))[0]
        hidden = j.a.dense_history(field.w,field.cfg,events[None])[0]
        readback = (hidden[:,j.a.DEST][:,slots].astype(float) -
                    events.astype(float)@field.P[j.a.DEST][slots].T + .375)
        difference = float(np.max(abs(direct-readback)))
        observed[name] = dict(addresses=inputs, drives=drives.tolist(),
            full_layers=field.cfg.layers, max_full_error=difference,
            hidden_sha256=digest(np.ascontiguousarray(hidden,dtype="<f4")))
        payloads[name] = drives
    g.check(j.a.a.digest(field.w,field.program)==PARENT,"G4 mutated")
    return dict(parent=PARENT, indices=slots, known_input_error=delta, sequences=observed,
                full_layer_batches=len(plans)),payloads


def compare_paths(ds,hs,tables,speeds,mean,cov):
    n = len(hs[0])
    seed = 84200+n
    a,b,counts = g.simulate(ds,hs,tables,[1.]*len(hs),N,seed)
    alt,x,other = g.simulate(ds,hs,tables,speeds,N,seed)
    W = g.roles(n)
    squares = (((b-mean)@W.T)**2).sum(axis=1)
    expected = float(np.trace(W@cov@W.T))
    observed = float(squares.mean())
    z = (b.mean(axis=0)-mean)/np.sqrt(np.diag(cov)/N)
    jz = float((observed-expected)/(squares.std(ddof=1)/np.sqrt(N)))
    return dict(count=N,seed=seed, physical=counts,theta=other,
                state_mismatch=int(np.count_nonzero(a!=alt)),
                boundary_error=float(np.max(abs(b-x))),
                observed_J=observed,expected_J=expected,J_z=jz,coordinate_z=z.tolist(),
                state_sha256=digest(np.ascontiguousarray(a,dtype="<i8")))


def compare(name,drives):
    n = drives.shape[1]
    ds,hs = j.c.physical(drives)
    ref = j.r.flow(drives[None],np.zeros_like(drives[None]))[0,-1]
    speeds = j.CLOCK[:len(hs)]
    W = g.roles(n)
    result = {}
    max_rate = max_mean = 0.
    for label,tables in g.schedules(hs):
        max_rate = max(max_rate, *(g.rate_error(t,h) for t,h in zip(tables,hs)))
        moments = g.moments(ds,hs,tables)
        mean,cov = g.read(moments,n)
        max_mean = max(max_mean,float(np.max(abs(mean-ref))))
        each = np.diag(W@cov@W.T)
        result[label] = dict(J=float(each.sum()),margin=float(each[0]),mean_pool=float(each[1]))
        if label == "online":
            correct = g.moments(ds,hs,tables,speeds)
            wrong = g.moments(ds,hs,tables,speeds,wrong=True)
            # Replace every proper suffix by neutral hazards. No future values
            # from that suffix may affect past or current online actions.
            unchanged = True
            for i in range(len(hs)-1):
                modified = hs.copy()
                modified[i+1:] = .5
                changed = g.online_sequence(modified)
                unchanged &= all(np.array_equal(tables[k],changed[k]) for k in range(i+1))
            action_changes = sum(int(np.sum(np.any(abs(np.diff(t,axis=0))>1e-11,axis=2)))
                                 for t in tables)
            online = dict(max_theta_error=float(np.max(abs(correct-moments))),
                broken_mean_error=float(np.max(abs(g.read(wrong,n)[0]-ref))),
                prefix_invariant=unchanged,within_step_state_changes=action_changes,
                table_sha256=digest(np.ascontiguousarray(tables,dtype="<f8")))
            if name == "transfer":
                online["paths"] = compare_paths(ds,hs,tables,speeds,mean,cov)
    best = min(g.fixed_names(n),key=lambda k:result[k]["J"])
    return dict(terminal_mean=ref.tolist(),role_means=(W@ref).tolist(),
                max_rate_error=max_rate,max_mean_error=max_mean,
                best_fixed=best,online_checks=online,methods=result)


def summaries(n, trials):
    totals = {key:sum(row["methods"][key]["J"] for row in trials.values())
              for key in next(iter(trials.values()))["methods"]}
    best = min(g.fixed_names(n),key=totals.get)
    totals['per_case_fixed'] = sum(row["methods"][row["best_fixed"]]["J"] for row in trials.values())
    summaries = {}
    for tag in ('independent','greedy',best,'per_case_fixed','future'):
        margins = [row["methods"][row["best_fixed"] if tag=="per_case_fixed" else tag]["J"]
                   -row["methods"]["online"]["J"] for row in trials.values()]
        summaries[tag] = dict(strict_batch_win=totals[tag]-totals['online']>1e-10,
                              wins=sum(x>1e-10 for x in margins),
                              losses=sum(x < -1e-10 for x in margins),
                              ties=sum(abs(x)<=1e-10 for x in margins))
    paths = trials["transfer"]["online_checks"]["paths"]
    checks = dict(rate=max(t["max_rate_error"] for t in trials.values()) < 1e-11,
                  mean=max(t["max_mean_error"] for t in trials.values()) < 1e-11,
                  clock=max(t["online_checks"]["max_theta_error"] for t in trials.values())<1e-11,
                  wrong_clock=max(t["online_checks"]["broken_mean_error"] for t in trials.values())>1e-5,
                  prefix=all(t["online_checks"]["prefix_invariant"] for t in trials.values()),
                  coupled_paths=paths["state_mismatch"]==0 and paths["boundary_error"]<1e-11,
                  stochastic=max(map(abs,paths["coordinate_z"]+[paths["J_z"]]))<=6)
    return dict(best_fixed=best,totals=totals,online_vs=summaries,checks=checks)


def run(weights):
    frozen = lock()
    pin,drives = source(weights)
    results = {}
    for n in (3,4):
        cases = {name:compare(name,x[:,:n]) for name,x in drives.items()}
        results[n] = dict(cases=cases,summary=summaries(n,cases))
    g.check(lock()==frozen,"source changed during run")
    return dict(frozen=frozen,source=pin,results=results,
                full_gate=all(x["max_full_error"]<2e-6 for x in pin["sequences"].values()),
                physical_model_stochastic=False,weights_modified=False,
                external_sampling_only=True,training=False,device_actions=0)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("weights",type=Path)
    print(json.dumps(run(p.parse_args().weights),sort_keys=True,indent=2,allow_nan=False))
