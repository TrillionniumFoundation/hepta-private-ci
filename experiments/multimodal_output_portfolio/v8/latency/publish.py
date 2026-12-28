"""Progressive publication. Every candidate is charged for its own file write and receipt."""
from pathlib import Path
import json
from control import aggregate


def path(g,budget,reserve,actual=False):
    elapsed=0
    seen=[]
    for j,h in enumerate(g['stages']):
        if actual:
            elapsed=h['ready_ns']
        else:
            elapsed+=h['compute_ns']+h['exit_ns']
        seen.append((j,elapsed,h['moment'],h['sampled_moment'],h['correct']))
        if j==2 or elapsed+reserve[j]>budget:
            break
    valid=[event for event in seen if event[1]<=budget]
    return seen,valid[-1] if valid else seen[0]


def analyze(groups,budget,reserve,actual=False):
    sets=[path(g,budget,reserve,actual) for g in groups]
    report=aggregate([e for _,e in sets],budget)
    report.update(attempted=[sum(seq[-1][0]==j for seq,_ in sets) for j in range(3)],
        worker_mean_ms=round(sum(seq[-1][1] for seq,_ in sets)/len(groups)/1e6,4),
        retained=sum(e[0]!=seq[-1][0] for seq,e in sets),
        candidate_sets=sum(len(seq) for seq,_ in sets))
    assert report['misses']==sum(seq[0][1]>budget for seq,_ in sets)
    for g,(seq,chosen) in zip(groups,sets,strict=True):
        if actual:
            assert len(seq)==len(g['stages']) and seq[-1][1]==g['wall_ns']
        if chosen[0]!=seq[-1][0]:
            assert chosen[1]<=budget<seq[-1][1]
    return report


def evaluate(log,measured):
    plan=log['plan']
    assert measured['plan']==plan
    cap=plan['deadlines_ns']
    test=log['external']+log['replica']
    return dict(simulated=[analyze(test,b,plan['worst']) for b in cap],
                no_reserve=[analyze(test,b,[0,0]) for b in cap],
                matched_trace=analyze(log['external'],cap[4],plan['worst']),
                measured=analyze(measured['published'],cap[4],plan['worst'],True))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    here=Path(__file__).resolve().parent
    read=lambda f:json.loads((here/f).read_text())
    print(json.dumps(evaluate(read('traces.json'),read('published.json')),indent=1))
