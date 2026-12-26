"""Research-only E6 intervention study. Run from a checkout of the pinned tree."""
from __future__ import annotations
import os
for name in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[name] = "1"
import copy
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import numpy as np
import scipy
from scipy.linalg import expm

if not __debug__:
    raise SystemExit("Run without -O for required invariant checks.")
HERE = Path(__file__).resolve().parent
SRC = "research/wsp_continuation_20261226_e044/safe_action_margin_v6"
ROOT = next(p for p in HERE.parents if (p / SRC).is_dir())
for line in (HERE / "pinned.sha256").read_text().splitlines():
    digest, filename = line.split()
    assert sha256((ROOT / SRC / filename).read_bytes()).hexdigest() == digest
sys.path.insert(0, str(ROOT / SRC))
import context
import worlds
import checkpoint_edit as codec
from worlds import risk, summary

E6 = (ROOT / "research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz").read_bytes()
assert sha256(E6).hexdigest() == "da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"
MODEL = codec.decode(E6)
del MODEL["nominal_raw"]  # held out from teachers and policy objects
CTX, BASE, OWN, ENUM = context.load_model_context(MODEL)
ETA = F(1)
RIDGE = 1 / 65536
RADIUS = F(5, 8)
R = float(RADIUS) * (1 - 2.0**-40)  # slack for binary64 checkpoint rounding
TRAIN_N, TEST_N, BOOTS = 64, 256, 4096
SEEDS = dict(train=873246125, test=711308921, bootstrap=692814735)
ARMS = ("e6", "raw_reset_only", "zero_reset_centers", "absorbing_hit", "zero_mass_input",
        "zero_bank_input", "analytic_p", "offset", "analytic_p_offset", "unaligned",
        "unaligned_analytic_p_offset", "aligned", "adam")
LAWS = ("learned", "independent")


def physiology():
    """Check regeneration and distinguish an absorbing first hit from endpoint mass."""
    orig = context.load_independent(MODEL["core"]["raw"], 31)
    shifted = orig.raw.copy()
    shifted[4:6] = 0
    changed = context.load_independent(shifted, 31)
    maxima = Counter()
    tables = {"zero_reset_centers": {}, "absorbing_hit": {}}
    for (dt, d), T in BASE.tables.items():
        g = orig.generator(d)
        g2 = changed.generator(d)
        assert np.array_equal(g[:31], g2[:31])
        hit = g.copy()
        hit[31:] = 0
        H = expm(dt * hit)
        Z = changed.transition(dt, d)
        for mat in (H, T, Z):
            assert np.all(np.isfinite(mat)) and np.all(mat >= -2e-12)
            assert np.max(abs(mat.sum(1) - 1)) <= 2e-11
        assert np.max(abs(H[:31, :31] - expm(dt * g[:31, :31]))) < 1e-11
        hit_minus_endpoint = H[:31, 31:].sum(1) - T[:31, 31:].sum(1)
        assert min(hit_minus_endpoint) > -1e-11
        for key, value in [
            ("max_generator_error", abs(g - MODEL["core"]["generators"][str(d)])),
            ("max_table_error", abs(T - orig.transition(dt, d))),
            ("max_row_error", abs(T.sum(1) - 1)),
            ("max_hit_minus_refractory", hit_minus_endpoint),
            ("max_reset_transition_delta", abs(T - Z))]:
            maxima[key] = max(maxima[key], float(np.max(value)))
        tables["absorbing_hit"][(dt, d)] = H
        tables["zero_reset_centers"][(dt, d)] = Z
    assert maxima["max_table_error"] < 1e-11
    assert np.count_nonzero(BASE.network["w1"][:, 3]) == 0
    return tables, dict(maxima, tables=len(BASE.tables), physical=orig.physical,
                        zero_w1_columns=np.where(~BASE.network["w1"].any(0))[0].tolist(),
                        words=sum(x.size for x in BASE.network.values()))


def compile_world(public):
    """Two tasks share every row and the same teacher, prior and support."""
    t = time.process_time()
    w = worlds.prepare(CTX, BASE, OWN, ENUM, public, MODEL, ETA, Counter(), teacher=True)
    x, y, z, checked = [[] for _ in range(3)], [[] for _ in range(3)], [[] for _ in range(3)], 0
    for n, (i, fee) in enumerate(w["augmented"]["keys"]):
        _, shift, _ = risk.terms(fee, ETA)
        reference = max(F(0), abs(2*w["posterior"][i]-1)-shift)
        e6_term = max(w["base_scores"][i, [0, 4, 5]])
        adjusted = [0., -np.inf, -np.inf, -np.inf, *w["base_scores"][i, 4:]]
        for a, target in enumerate(w["targets"][n]):
            if target is None:
                continue
            x[a].append(w["hidden"][i])
            y[a].append(float(target) - w["out"][i, a])
            z[a].append(float(target - reference) + e6_term - w["out"][i, a])
            adjusted[a + 1] = float(target - reference) + e6_term
        # Values tie across terminals whenever p=1/2. Gauge identifies
        # continue/terminate and which continuation, not terminal identity.
        winner = int(np.argmax(adjusted))
        expert = w["unrestricted"][n]
        grouped = lambda a: a if a in (1, 2, 3) else 0
        if grouped(winner) == grouped(expert):
            checked += 1
    terms = []
    for a in range(3):
        X = np.asarray(x[a], dtype=float).reshape(-1, 49)
        Y = np.column_stack([y[a], z[a]])
        terms.append((X.T @ X, Y.T @ X, np.square(Y).sum(0), len(X)))
    return terms, len(w["states"]), len(w["targets"]), checked, time.process_time()-t


def fit(rows):
    """Ridge residual projection in a common ball, directly or by projected Adam."""
    sums = [tuple(sum(col) for col in zip(*blocks)) for blocks in zip(*(r[0] for r in rows))]
    n = sum(b[3] for b in sums)
    G = np.stack([b[0]/n + RIDGE*np.eye(49) for b in sums])
    B = np.stack([b[1] / n for b in sums], axis=1)
    C = sum(b[2] for b in sums) / n
    stats = dict(legal_rows=[b[3] for b in sums], states=sum(r[1] for r in rows),
                 augmented=sum(r[2] for r in rows), teacher_group_agreements=sum(r[3] for r in rows),
                 compilation_cpu_s=sum(r[4] for r in rows))
    trial = {}

    def gram(x):
        return (G @ x[:, :, None])[:, :, 0]

    for label, j in [("unaligned", 0), ("aligned", 1), ("adam", 1)]:
        t = time.process_time()
        b = B[j]
        if label == "adam":
            x = np.zeros((3, 49))
            m, v = x.copy(), x.copy()
            for step in range(1, 4097):
                g = 2*(gram(x)-b)
                m = .9*m + .1*g
                v = .999*v + .001*g**2
                x -= .01*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
                x *= R / max(np.linalg.norm(x), R)
        else:
            eig, V = np.linalg.eigh(G)
            assert eig.min() > RIDGE/2
            proj = (V.swapaxes(1, 2) @ b[:, :, None])[:, :, 0]

            def solution(mu):
                return (V @ (proj/(eig+mu))[:, :, None])[:, :, 0]

            lo, hi = 0., 1.
            while np.linalg.norm(solution(hi)) > R:
                hi *= 2
            if np.linalg.norm(solution(0)) > R:
                for _ in range(90):
                    mid = (lo+hi)/2
                    if np.linalg.norm(solution(mid)) > R:
                        lo = mid
                    else:
                        hi = mid
            else:
                hi = 0.
            x = solution(hi)
        cpu = time.process_time()-t
        raw, receipt = codec.apply(E6, x, RADIUS)
        assert codec.restore(raw, E6, receipt) == E6
        try:
            codec.restore(raw[:-1], E6, receipt)
        except ValueError:
            pass
        else:
            raise AssertionError("stale rollback did not fail")
        net = codec.decode(raw)["network"]
        actual = np.column_stack([np.asarray(net["w2"]) - BASE.network["w2"],
                                  np.asarray(net["b2"]) - BASE.network["b2"]])[:3]
        stats[label] = dict(objective=float(C[j]+np.sum(actual*(gram(actual)-2*b))),
                            before=float(C[j]), norm=float(np.linalg.norm(actual)),
                            solver_cpu_s=cpu, gradients=4096 if label=="adam" else 0,
                            receipt=receipt, byte_rollback=True, stale_rollback_rejected=True)
        if label != "adam":
            stats[label].update(multiplier=hi, stationarity_l2=float(
                np.linalg.norm(gram(actual)+hi*actual-b)))
        trial[label] = raw
    return trial, stats


def make_actors(trial):
    actors = {"e6": BASE}
    for label, raw in trial.items():
        m = codec.decode(raw)
        del m["nominal_raw"]
        actors[label] = CTX.deploy["NumpyPolicy"](m)
    tables, _ = physiology()
    for label in ("raw_reset_only", "zero_reset_centers", "absorbing_hit",
                  "zero_mass_input", "zero_bank_input"):
        m = copy.deepcopy(MODEL)
        if label in ("raw_reset_only", "zero_reset_centers"):
            m["core"]["raw"][4:6] = [0., 0.]
        if label in tables:
            for row in m["core"]["tables"]:
                row["matrix"] = tables[label][row["dt"], row["drive"]].tolist()
        if label in ("zero_mass_input", "zero_bank_input"):
            w = np.array(m["network"]["w1"])
            sl = slice(43, 76) if label == "zero_mass_input" else slice(76, 85)
            w[:, sl] = 0.
            m["network"]["w1"] = w.tolist()
        actors[label] = CTX.deploy["NumpyPolicy"](m)
    global ACTORS, NOMINAL
    ACTORS = actors
    NOMINAL = context.load_independent(codec.decode(E6)["nominal_raw"], 31)


def observe(public, check):
    """Evaluate every positive-probability path. Cache decisions independently of law."""
    t = time.process_time()
    counts = Counter()
    preds, decisions = {}, {}

    def choose(label, state):
        key = context.canonical(state)
        if (label, key) in decisions:
            return decisions[label, key]
        source = "unaligned" if label.startswith("unaligned") else label if label in ACTORS else "e6"
        if (source, key) not in preds:
            preds[source, key] = ACTORS[source].predict(public, state)
            counts["actor_calls"] += 1
        result = preds[source, key]
        q = list(result["q"])
        if label == "raw_reset_only":
            assert result == preds["e6", key]
            counts["raw_only_identity"] += 1
        if "analytic_p" in label or "offset" in label:
            p = result["bank"][7] if "analytic_p" in label else result["belief"]
            shift = risk.terms(F(state["charges"]), ETA)[1] if "offset" in label else F(0)
            z = 2*F(p)-1
            q[4], q[5] = float(-z-shift), float(z-shift)
        assert np.isfinite(q).all()
        mask = CTX.legal(public, state)
        action = int(np.argmax(np.where(mask, q, -np.inf)))
        decisions[label, key] = action
        return action

    def recurse(label, oracle, state, fee, mass, payoff):
        a = choose(label, state)
        if a == 0:
            payoff[-fee] += mass
            return mass
        if a in (4, 5):
            prob = F(oracle.posterior(state))
            correct = prob if a == 5 else 1-prob
            payoff[1-fee] += mass*correct
            payoff[-1-fee] += mass*(1-correct)
            return mass
        due = CTX.due_request(public, state, a)
        outcomes = [(F(1), None)]
        if due is not None:
            pred = oracle.belief(state) @ oracle.transitions[state["tick"]] @ oracle.emissions[due-1]
            f = public["failure_probability"]
            weights = [F(f), F(float((1-f)*pred[0])), F(float((1-f)*pred[1]))]
            total = sum(weights)
            assert abs(float(total)-1) < 1e-11
            outcomes = [(weights[0]/total, dict(failure=True, observation_tick=due))]
            outcomes += [(weights[y+1]/total, dict(observation=y, observation_tick=due)) for y in (0, 1)]
        calls = mass
        for weight, effect in outcomes:
            if weight:
                child = CTX.successor(public, state, a, effect)
                cost = F(child["charges"] - state["charges"])
                calls += recurse(label, oracle, child, fee+cost, weight*mass, payoff)
        return calls

    record = {}
    for name, law in zip(LAWS, (OWN, NOMINAL)):
        oracle = CTX.Oracle(public, law, MODEL["confusion"])
        if check:
            states, graph, posterior, _ = worlds.graph(CTX, BASE, law, ENUM, public, MODEL)
            aug = risk.augment(graph, states, Counter())
        for label in ARMS:
            pmf = defaultdict(F)
            calls = recurse(label, oracle, CTX.initial(public), F(0), F(1), pmf)
            assert sum(pmf.values()) == 1 and min(pmf.values()) >= 0 and 1 <= calls <= 7
            assert label != "offset" or calls >= record[name, "e6"]["calls"]
            record[name, label] = dict(payoff=dict(pmf), calls=calls)
            if check:
                actions = bytes(choose(label, states[i]) for i, _ in aug["keys"])
                verified = risk.policy_pmf(graph, posterior, aug, actions, Counter())
                assert verified["payoff"] == dict(pmf) and verified["calls"] == calls
                counts["full_graph_checks"] += 1
        assert record[name, "raw_reset_only"] == record[name, "e6"]
    roots = {label: choose(label, CTX.initial(public)) for label in ARMS}
    counts["cpu_s"] = time.process_time()-t
    return record, roots, counts


def stats(rows):
    """Same multinomial world multiplicities for every candidate and both laws."""
    n = len(rows)
    draws = np.random.default_rng(SEEDS["bootstrap"]).multinomial(n, [1/n]*n, size=BOOTS) / n
    result, contrasts = {}, {}
    for law in LAWS:
        result[law] = {}
        boot = {}
        for label in ARMS:
            pmfs = [row[0][law, label] for row in rows]
            exact = worlds.pool(pmfs, ETA)
            support = sorted({k for p in pmfs for k in p["payoff"]})
            P = np.zeros((n, len(support)))
            index = {k:i for i,k in enumerate(support)}
            for i, q in enumerate(pmfs):
                for r, prob in q["payoff"].items():
                    P[i, index[r]] = float(prob)
            rewards = np.array(support, dtype=float)
            calls = np.array([float(q["calls"]) for q in pmfs])

            def assess(W):
                mix = W @ P
                mean = mix @ rewards
                tail = -20 * (np.minimum(mix, np.maximum(.05-(mix.cumsum(1)-mix), 0)) @ rewards)
                cost = W @ calls
                return np.column_stack([mean, tail, cost, mean-tail/4-cost/100])

            fields = ("mean", "pooled_CVaR95", "calls", "J")
            projected = [float(exact[k]) for k in fields]
            assert np.max(abs(assess(np.full((1, n), 1/n))[0]-projected)) < 1e-10
            boot[label] = np.concatenate([assess(w) for w in np.array_split(draws, 16)])
            result[law][label] = dict(zip(fields, projected))
        contrasts[law] = {}
        for first, second in [(a, "e6") for a in ARMS[1:]] + [
                ("aligned", "adam"), ("aligned", "unaligned"),
                ("unaligned_analytic_p_offset", "analytic_p_offset")]:
            delta = boot[first] - boot[second]
            margins = np.quantile(delta, [.025, .975], axis=0)
            contrasts[law][first+"-"+second] = {
                k: dict(delta=result[law][first][k]-result[law][second][k],
                        paired_percentile_95=margins[:, i].tolist())
                for i,k in enumerate(fields)}
    return result, contrasts


def main():
    smoke = sys.argv[1:] == ["--smoke"]
    assert smoke or not sys.argv[1:]
    t = time.perf_counter()
    audit = physiology()[1]
    training = worlds.sample(412 if smoke else SEEDS["train"], 2 if smoke else TRAIN_N, "train")
    with ProcessPoolExecutor(3) as pool:
        rows = list(pool.map(compile_world, training))
    trial, fits = fit(rows)
    test = worlds.sample(847 if smoke else SEEDS["test"], 3 if smoke else TEST_N, "test")
    signature = lambda p: context.canonical({k:p[k] for k in worlds.DOMAIN})
    assert not set(map(signature, training)).intersection(map(signature, test))
    with ProcessPoolExecutor(3, initializer=make_actors, initargs=(trial,)) as pool:
        rows = list(pool.map(observe, test, [i < 4 for i in range(len(test))]))
    metrics, intervals = stats(rows)
    root_changes = {label: sum(row[1][label] != row[1]["e6"] for row in rows) for label in ARMS}
    report = dict(smoke=smoke, e6=codec.pin(E6), source=codec.pin(Path(__file__).read_bytes()),
                  version=[sys.version.split()[0], np.__version__, scipy.__version__],
                  train=len(training), test=len(test), bootstrap=BOOTS, audit=audit, fit=fits,
                  roots_changed=root_changes, performance=metrics, paired=intervals,
                  execution=sum((r[2] for r in rows), Counter()), wall_s=time.perf_counter()-t,
                  status="isolated_research_no_adoption")
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
