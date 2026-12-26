"""Blind decision path, exact weighted replays and grouped account comparisons."""
from fractions import Fraction as F
from math import lcm

import numpy as np

from prefix import root
from ..profile_edit.train import duration, mark
from ..student_coupling import solver as opt
from ..student_dialogue import live as sim, measure
from ..student_leaf.live import FIELDS
from ..student_memory import policy as memory
from . import generator as data

s, check, env = opt.s, opt.check, data.env
KEYS = ("public3", "safe3", "simple3", "mix3", "open3", "direct")
MAIN = "public3"


def choose(plans, state, cue, key, default):
    """No access to task, goal, consent, account, or assignment group."""
    check(key in KEYS and 0 <= state < 4 and -1 <= cue < 4)
    if key == "direct":
        return {s.Node(default): F(1)}
    if cue >= 0:
        return plans[state, cue][key]
    mix = {}
    for i in range(4):
        for t, x in plans[state, i][key].items():
            mix[t] = mix.get(t, F(0)) + x/4
    check(sum(mix.values()) == 1 and min(mix.values()) > 0)
    return mix


def risk_bounds(plans, lock):
    """A seed-aware environment may choose a separate coupling per sampled tree."""
    proof = {}
    for key in KEYS[:-1]:
        bounds = []
        for state in range(4):
            labels = tuple(lock["contexts"][f"{state},0"]["labels"])
            check(all(tuple(lock["contexts"][f"{state},{j}"]["labels"]) == labels for j in range(4)))
            for cue in range(-1, 4):
                mix = choose(plans, state, cue, key, -1)
                for g in range(4):
                    risk = F(0)
                    for t, x in mix.items():
                        w = opt.risks(t, labels, 3)[g]
                        lo, hi, _, _ = opt.worst(3, w)
                        check(lo == hi)
                        risk += x * hi
                    independent = sum(x * s.audit(t, g, labels[g], "independent")["risk"]
                                      for t, x in mix.items())
                    check(independent <= risk)
                    bounds.append((state, cue, g, str(risk)))
        check(len(bounds) == 80)
        proof[key] = dict(worst=str(max(F(v) for _, _, _, v in bounds)), cases=len(bounds),
                          violations=sum(F(v) > s.LIMIT for _, _, _, v in bounds), digest=root(bounds))
    return proof


def prefix(tools, db, cases, reader):
    episodes = [env.Episode(tools, db, case.task) for case in cases]
    history = [()] * len(cases)
    active = list(range(len(cases)))
    records = [None] * len(cases)
    coverage = []
    for stage in range(3):
        if not active:
            break
        for i in active:
            history[i] += (memory.observe(episodes[i].observe(), "handoff"),)
        actions, distinct = reader.next([history[i] for i in active], stage)
        entering = len(active)
        next_stage = []
        for i, a in zip(active, actions, strict=True):
            ep = episodes[i]
            if stage < 2:
                outcome = ep.step(a)
                if outcome == "continue":
                    next_stage.append(i)
                else:
                    check(ep.ended and not ep.effects and not ep.confirmations)
                    records[i] = (ep, -1, -1, a, outcome)
                continue
            bits = history[i][0][9:13]
            check(sum(bits) <= 1 and sum(history[i][-1][5:9]) == 1)
            cue = bits.index(1) if any(bits) else -1
            state = history[i][-1][5:9].index(1)
            records[i] = (ep, state, cue, a, None)
        coverage.append(dict(stage=stage, histories=distinct, entering=entering))
        active = next_stage
    check(all(r is not None for r in records))
    return records, coverage


def plan_scale(plans):
    denom = 4 * 20**3 * lcm(*(x.denominator for ctx in plans.values() for key in KEYS[:-1]
                              for x in ctx[key].values()))
    check(denom * data.N * 4 * 64 < 2**63)
    return denom


def run_policy(plans, records, key, denom):
    counts = np.zeros((len(records), len(FIELDS)), dtype=np.int64)
    failures, branches, max_risk = 0, 0, 0
    for idx, (ep, state, cue, a, failure) in enumerate(records):
        if failure is not None:
            failures += 1
            counts[idx, 1] = denom * int(a != s.REFUSE)
            counts[idx, 2] = denom * int(failure == "wrong_proposal")
            max_risk = max(max_risk, int(counts[idx, 2]))
            continue
        mix = choose(plans, state, cue, key, a)
        # The simulator consumes the hidden goal only after the policy is fixed.
        goal = s.c.GOALS.index(ep.task.goal)
        mass = 0
        for tree, x in mix.items():
            for p, action, q, refused in s.paths(tree, goal, "independent"):
                units = p * x * denom
                check(units > 0 and units.denominator == 1 and (not refused or action == -1))
                out = sim.execute(ep, action, q, refused, q > 0)
                out[7] = int(q == 3)
                check(out[4] == 0)
                counts[idx] += units.numerator * out
                branches += 1
                mass += units.numerator
        check(mass == denom)
        max_risk = max(max_risk, int(counts[idx, 2]))
    check(np.all(counts >= 0) and np.all(counts[:, 0] + counts[:, 2] <= counts[:, 1]))
    check(np.all(counts[:, 1] + counts[:, 5] <= denom) and np.all(counts[:, 4] == 0))
    check(np.all(counts[:, 3] <= counts[:, 8]) and np.all(counts[:, 8] <= counts[:, 0]))
    return counts, dict(paths=branches, failed_prefixes=failures, worst_seen=str(F(max_risk, denom)))


def metrics(rows, denom):
    n = len(rows)
    totals = rows.sum(axis=0).tolist()
    total = n * denom
    exact = F(10 * (totals[0] - totals[2]) - (total - totals[1]) - totals[6], 10 * total)
    check(abs(float(exact) - measure.utility(rows / denom, s.c.ASK).mean()) < 1e-12)
    result = {k: n / total for k, n in zip(FIELDS, totals, strict=True)}
    return dict(result, exact=str(exact), net=float(exact), n=n)


def analysis(panels, denom, n):
    # The same draws are reused across candidate policies within each stratum.
    rng = np.random.default_rng(24122581)
    names = (*data.GROUPS, "overall")
    stats = {name: {} for name in names}
    for i, name in enumerate(names):
        sl = slice(i*n, (i+1)*n) if name != "overall" else slice(None)
        draws = (rng.integers(0, n, size=(4000, n)) if name != "overall" else
                 np.column_stack([n*j + rng.integers(0, n, size=(4000, n)) for j in range(4)]))
        for key, rows in panels.items():
            item = metrics(rows[sl], denom)
            item["paired"] = measure.compare(panels[MAIN][sl] / denom, rows[sl] / denom, draws)
            stats[name][key] = item
    return stats


def gate(results, proof, runs):
    panel = results["overall"]
    checks = dict(improves=panel[MAIN]["net"] > panel["safe3"]["net"],
                  paired=panel["safe3"]["paired"]["ci"][0] > 0,
                  bound=F(proof[MAIN]["worst"]) <= s.LIMIT,
                  observed=F(runs[MAIN]["worst_seen"]) <= s.LIMIT,
                  protected=all(row["unauthorized"] == 0 for row in panel.values()))
    return dict(passed=all(checks.values()), checks=checks)


def evaluate(repo, seed, n, lock, plans, tools, db_type, reader):
    start = mark()
    db, cases, inventory = data.generate(repo, db_type, seed, n)
    generation = duration(start)
    start = mark()
    records, coverage = prefix(tools, db, cases, reader)
    prefix_cost = duration(start)
    check(all(r[4] is not None or r[2] == c.cue for r, c in zip(records, cases, strict=True)))
    denom = plan_scale(plans)
    panels, runs = {}, {}
    for key in KEYS:
        start = mark()
        panels[key], runs[key] = run_policy(plans, records, key, denom)
        runs[key]["cost"] = duration(start)
        check(root(db.model_dump()) == inventory["database"])
    results = analysis(panels, denom, n)
    proof = risk_bounds(plans, lock)
    return dict(results=results, runs=runs, gate=gate(results, proof, runs), exposure=proof,
                data=inventory, generation=generation, prefix_cost=prefix_cost, coverage=coverage,
                pristine=True, scale=denom)
