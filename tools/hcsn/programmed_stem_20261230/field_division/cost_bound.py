"""Paired, synthetic metadata stress. No sample-level model selection."""
from pathlib import Path
import json
from itertools import product

HERE = Path(__file__).resolve().parent


def floor_delta(gain,loss,k):
    # Two virtual copies of every example: conventional and switched axes.
    return gain-loss-min(2*gain,k)


def check_toy():
    count = 0
    for items in product((-1,0,1),repeat=4):
        flips = [sum(v*t for v,t in zip(items*2,mask,strict=True))
                 for mask in product((0,1),repeat=8)]
        budgets = [i.bit_count() for i in range(256)]
        for k in range(9):
            direct = sum(items)-max(v for v,b in zip(flips,budgets,strict=True) if b<=k)
            assert direct==floor_delta(items.count(1),items.count(-1),k)
            count += 1
    return count


def evaluate(p):
    a,b = p['tests']['parent'],p['tests']['raw_swap']
    N = p['n']
    gain,loss = a['gain_vs_swap'],a['loss_vs_swap']
    assert gain-loss==a['correct']-b['correct']
    return dict(virtual_tasks=2*N,old_score=a['correct']+b['correct'],
        correct_tag_score=2*a['correct'],correct_tag_gain=gain-loss,
        first_nonpositive_budget=max(0,gain-loss),
        one_wrong_tag_can_damage_legacy=bool(gain),
        bounds=[dict(errors_at_most=k,worst_net=floor_delta(gain,loss,k),
                    cost_ceiling_per_task=floor_delta(gain,loss,k)/(2*N))
                for k in [0,1,N//10,N//2,gain-loss,2*N]])


if __name__=='__main__':
    import sys
    v = json.loads((HERE/'RESULTS.json').read_bytes())['panels']
    report = dict(observed_policy=False,context='two virtual copies per known row',
                  toy_budget_checks=check_toy(),
                  known={k:evaluate(p) for k,p in v.items()})
    with Path(sys.argv[1]).open('x') as f:
        json.dump(report,f,sort_keys=True,indent=1)
        f.write('\n')
    print(json.dumps(report))
