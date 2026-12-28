"""Causal training-prefix replay with held-out STRIPS execution and cached planning."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'student'), str(HERE.parent/'compose')]
from panel import PIN, DOMAINS, cases
from solver import (collect, merge, fit, fingerprint, domain, walk, problem,
                    compile_solver, plan, execute)
from compose import match, chain_plan
from acquire import schedule, central
from witness import frontier

STEPS = (16, 32, 64)
SEEDS = 64
METHODS = ('retain', 'wake', 'stale', 'ucb', 'uniform', 'pair', 'batch', 'random', 0, 1, 2, 3)


def streams(d, rep, tasks, env):
    return [list(walk(d, j if rep == 0 else f'active/{rep}/{j}', task, env))
            for j,task in enumerate(tasks)]


def prepare(d, tasks, env):
    # Costs of all methods are prefix observations. Dev and oracle comparisons are annotated.
    models, records = {}, []
    sequences = [streams(d,rep,tasks,env) for rep in range(SEEDS+1)]
    orders = {a:[schedule(a,logs,rep,d) for rep,logs in enumerate(sequences)]
              for a in ('retain', 'wake')}
    for rep in range(SEEDS+1):
        logs = sequences[rep]
        complete = fit(collect(e for traj in logs for e in traj))
        names, sufficient = (frontier(logs,x) for x in (False,True))
        assert names <= sufficient
        controls = {str(rule):schedule(rule,logs,rep,d) for rule in METHODS}
        assert orders['retain'][rep] == controls['retain']
        start = 1 if rep <= 32 else 33
        other = start + (rep - start + 1) % 32
        controls['yoked'] = [(j - other + rep) % 4 for j in orders['retain'][other]]
        matched = start + (rep - start + 4) % 32
        for a in ('retain', 'wake'):
            controls[a+'_matched'] = orders[a][matched]
        menus = {key:list(central(d,rep,tasks,env,use_pairs))
                 for key,use_pairs in (('menu',False),('pairs',True))}
        for budget in STEPS:
            def add(arm, packets):
                stats = merge([collect(x) for x in packets])
                assert stats == collect([event for x in packets for event in x])
                counts = tuple(map(len,packets))
                assert sum(counts) == budget
                m = fit(stats)
                tag = fingerprint(m)
                assert models.setdefault(tag,m) == m
                records.append(dict(domain=d, rep=rep, budget=budget, arm=arm, tag=tag,
                                    allocation=counts, names=int(set(m)==set(complete)),
                                    same=int(m==complete), exact=int(m==env), action_count=len(m),
                                    composition=int(bool(match(m))),
                                    min_names=names, min_model=sufficient))
            for key, order in controls.items():
                used = Counter(order[:budget])
                add(key,[seq[:used[j]] for j,seq in enumerate(logs)])
            add('copies', [logs[rep % 4][:budget//4]]*4)
            for name,menu in menus.items():
                add(name, [[e for j,e in menu[:budget] if j == k] for k in range(4)])
    return records, models


def score(binary, env, task, model):
    count, seq = plan(binary,model,task)
    status, calls = execute(env,task,seq)
    fixed = (int(status=='success'),count,calls)
    if not match(model):
        return fixed + fixed
    ordered, rounds = chain_plan(model,task)
    if ordered is None:
        return fixed + fixed
    result, ncalls = execute(env,task,ordered)
    return fixed + (int(result=='success'),rounds,ncalls)


def totals(raw):
    return tuple(sum(col) for col in zip(*raw,strict=True))


def utility(v):
    return v[0]*16384 - v[1] - 8*v[2]


def evaluate(root, d, binary, pool):
    rows = cases(root,d)
    env = domain(rows[0][1].parent/'domain.pddl')
    records, models = prepare(d,[problem(p) for _,p in rows[:4]],env)
    print(d, len(models), flush=True, file=sys.stderr)
    # All searches use only the frozen fitted model. The environment checks returned actions.
    dev = [problem(p) for _,p in rows[4:8]]

    primary = [problem(p) for n,p in rows[8:] if n <= 32]
    extra = [problem(p) for n,p in rows[8:] if n > 32 and len(problem(p)[0]) <= 32]
    tags = sorted(models)
    scores = {}
    for tag in tags:
        test = list(pool.map(lambda task: score(binary,env,task,models[tag]), dev + primary + extra))
        cut = len(dev)
        scores[tag] = (utility(totals(test[:cut])), totals(test[cut:cut+len(primary)]),
                       totals(test[cut:]))
    for row in records:
        selection, regular, corrected = scores[row['tag']]
        row.update(dev=selection, cases=len(primary), allcases=len(primary)+len(extra),
                   result=regular, corrected=corrected)
    return records


def run(root, tmp, workers=2):
    git = ['git','-C',str(root)]
    assert subprocess.check_output(git + ['rev-parse','HEAD'],text=True).strip() == PIN
    subprocess.run(git + ['diff','--exit-code','HEAD','--',*['classical/'+d for d in DOMAINS]],check=True)
    binary = compile_solver(tmp)
    with ThreadPoolExecutor(workers) as pool:
        for d in DOMAINS:
            yield from evaluate(root,d,binary,pool)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as tmp:
        for item in run(Path(sys.argv[1]),tmp):
            print(json.dumps(item,separators=(',',':')))
