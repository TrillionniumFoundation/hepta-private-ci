"""Rebuild the calibrated allocation trees and evaluate 128 disjoint pairs of walks."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from tree import source, train, decide, masks
from replay import (STEPS, PIN, DOMAINS, score, utility, totals, problem,
                    streams, schedule, central, compile_solver, collect, merge, fit,
                    fingerprint)

EXCHANGE = ['names_free','names_price','model_free','model_price']
PAIRS = range(65,321,2)


def policies(logs,plans,b,d,r):
    arms = {str(j):tuple(b*int(j==i) for i in range(4)) for j in range(4)}
    arms['uniform'] = (b//4,)*4
    for rule in ['retain','wake']:
        visited = Counter(schedule(rule,logs,r,d)[:b])
        arms[rule] = tuple(visited[k] for k in range(4))
    for kind in ['names','model']:
        for key,trained in plans[kind+str(b)].items():
            arm = kind+'_'+key
            if arm in EXCHANGE:
                teachers = (map(lambda e:e[0][0],seq) for seq in logs)
                arms[arm] = decide(trained[1],b,teachers)
            else:
                arms[arm] = tuple(trained[1])
    return arms


def batch(d,env,tasks,plans):
    models, records = {}, []
    for first in PAIRS:
        seqs = [streams(d,i,tasks,env) for i in (first,first+1)]
        per_budget = {b:[policies(t,plans,b,d,first+i) for i,t in enumerate(seqs)] for b in STEPS}
        for i,logs in enumerate(seqs):
            rep = first+i
            full = fit(collect(e for seq in logs for e in seq))
            _,table,names = masks(logs)
            target = 0
            for x in table[:,-1]:
                target |= int(x)
            menu = list(central(d,rep,tasks,env,True))
            cache = {}
            for b,choices in per_budget.items():
                arms = dict(choices[i])
                arms.update({k+'_matched':choices[1-i][k] for k in EXCHANGE})
                arms['copies'] = (b//4,)*4
                arms['pairs'] = tuple(sum(j==u for j,_ in menu[:b]) for u in range(4))
                for arm,amounts in arms.items():
                    assert sum(amounts)==b and min(amounts)>=0
                    if arm=='pairs':
                        m = fit(collect(e for j,e in menu[:b]))
                    elif arm=='copies':
                        packet = collect(logs[rep%4][:b//4])
                        m = fit(merge([packet]*4))
                        assert m==fit(packet)
                    else:
                        if amounts not in cache:
                            packets = [collect(t[:n]) for n,t in zip(amounts,logs,strict=True)]
                            m = fit(merge(packets))
                            seen = 0
                            for j,q in enumerate(amounts):
                                seen |= int(table[j,q])
                            assert (seen==target)==(m==full)
                            assert (seen&names==names)==(set(m)==set(full))
                            cache[amounts] = m
                        m = cache[amounts]
                    tag = fingerprint(m)
                    assert models.setdefault(tag,m)==m
                    records.append(dict(domain=d,rep=rep,budget=b,arm=arm,allocation=amounts,
                                        tag=tag,names=int(set(m)==set(full)),same=int(m==full)))
    return records,models


def evaluate(root,d,plans,binary,pool):
    files,env,tasks = source(root,d)
    rows,models = batch(d,env,tasks,plans)
    print(d,len(models),len(rows),flush=True,file=sys.stderr)
    cases = [problem(p) for _,p in files[4:8]]
    panel = [problem(p) for n,p in files[8:] if n<=32]
    assert len(panel)==dict(blocks=54,ferry=22,gripper=5,miconic=42)[d]
    values = {}
    for tag,model in sorted(models.items()):
        outcomes = list(pool.map(lambda task:score(binary,env,task,model),cases+panel))
        values[tag] = utility(totals(outcomes[:4])),totals(outcomes[4:])
    for row in rows:
        row['dev'],row['result'] = values[row['tag']]
        yield row


def run(root,path):
    git = ['git','-C',str(root)]
    assert subprocess.check_output(git+['rev-parse','HEAD'],text=True).strip()==PIN
    subprocess.run(git+['diff','--exit-code','HEAD','--',*['classical/'+d for d in DOMAINS]],check=True)
    plans = train(root)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(2) as pool, gzip.open(path,'wt') as out:
        binary = compile_solver(tmp)
        print(json.dumps(plans,sort_keys=True),file=out)
        for d in DOMAINS:
            for record in evaluate(root,d,plans,binary,pool):
                print(json.dumps(record,sort_keys=True,separators=(',',':')),file=out)
            out.flush()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run(Path(sys.argv[1]),sys.argv[2])
