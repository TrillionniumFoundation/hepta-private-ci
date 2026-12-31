"""Offline representability only. The module emits no prompts, reference values or working traces."""
from pathlib import Path
import argparse,sys,json
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from extract import inputs,N,MODES,D,sha,SOURCE_SHA
from markers import reference,audit,test
from reachable import Solver

SYSTEMS=('once','tree','dag')
LEVELS=(1,2,3)
def show(obj):
    print(json.dumps(obj,sort_keys=True,indent=1,allow_nan=False))

def verify():
    raw=(D/'FREEZE.sha256').read_bytes()
    for line in raw.decode('ascii').splitlines():
        digest,name=line.split('  ')
        assert (D/name).resolve().parent==D and sha((D/name).read_bytes())==digest
    return sha(raw)

def load(folder,profile):
    # The hidden answer file is never touched by the inventory phase.
    texts,inventory,meta=inputs(folder/'main/questions.json')
    if not profile:return meta
    assert json.loads((D/'PROFILE.json').read_bytes())==json.loads(json.dumps(meta))
    raw=(folder/'test.jsonl').read_bytes()
    assert sha(raw)==SOURCE_SHA
    rows=[json.loads(row) for row in raw.splitlines()]
    assert [row['question'] for row in rows]==texts
    explanations=[row['answer'] for row in rows]
    targets=[reference(m) for m in explanations]
    return inventory,targets,explanations

def curve(rows,mode):
    sizes=len(rows)
    values=[r[mode] for r in rows]
    cum=[sum(v<=k for v in values) for k in LEVELS]
    return dict(n=sizes,cumulative=cum,first=[values.count(k) for k in LEVELS],miss=sizes-cum[-1],
                including_copy=[sum(v<=k or r['leaf'] for r,v in zip(rows,values,strict=True))
                                for k in LEVELS])
def report(rows):
    return dict(copy=sum(r['leaf'] for r in rows),**{k:curve(rows,k) for k in SYSTEMS})

def summarize_marks(rows):
    status=Counter()
    for row in rows:status.update(row['status'])
    marks={k:sum(z[k] for z in rows) for k in ('markers','complete','last','complete_last')}
    marks['validation']=dict(status)
    marks['counts']=dict(sorted(Counter(r['markers'] for r in rows).items()))
    marks['steps_on_valid']=dict(sorted(Counter(
        r['operations'] for r in rows if r['complete']).items()))
    for m in MODES:
        marks[m]=dict(
            whole=sum(r[m]['whole'] for r in rows),
            full_le_three=sum(r[m]['whole'] and r['operations']<=3 for r in rows),
            valid_subsequence=[sum(r[m]['witness']<=k for r in rows) for k in LEVELS],
            # Count strict dependencies. A multi-operation expression in one marker is not a marker chain.
            prior_needed=sum(r[m]['witness']<=3 and r[m]['witness']>r['final_steps'] for r in rows))
    return marks

def run(folder):
    from markers import MARKERS,validate
    assert test()
    frozen=verify()
    inventories,answers,explanations=load(folder,True)
    sham=answers[1:]+answers[:1]
    marks=[]
    measured={mode:[] for mode in MODES}
    control={mode:[] for mode in MODES}
    for i,(inv,t,other,raw) in enumerate(zip(inventories,answers,sham,explanations,strict=True)):
        summary=audit(raw,inv,t)
        matches=MARKERS.findall(raw)
        last=validate(matches[-1])[0] if matches else None
        summary['final_steps']=last.steps if last else 0
        marks.append(summary)
        previous=None
        for mode in MODES:
            solver=Solver(inv[mode])
            good,bad=solver.minimum(t),solver.minimum(other)
            measured[mode].append(good)
            control[mode].append(bad)
            assert summary[mode]['witness']>=good['dag']
            if previous:
                for group in (measured,control):
                    assert all(group[previous][-1][s]>=group[mode][-1][s] for s in SYSTEMS)
            previous=mode
        if (i+1)%200==0:print('checked rows',i+1,file=sys.stderr,flush=True)
    results=dict(frozen=frozen,n=N,identical_after_rotation=sum(x==y for x,y in zip(answers,sham)),
                 arithmetic_markers=summarize_marks(marks))
    for name,rows in [('actual',measured),('cyclic_control',control)]:
        results[name]={m:report(rows[m]) for m in MODES}
    roll={}
    for m in MODES:
        roll[m]={}
        for s in SYSTEMS:
            flags=[]
            for k in LEVELS:
                turns=Counter((a[s]<=k,b[s]<=k) for a,b in zip(measured[m],control[m],strict=True))
                flags.append(dict(both=turns[True,True],reference_only=turns[True,False],
                                  rotated_only=turns[False,True],neither=turns[False,False]))
            roll[m][s]=flags
    results['transitions_vs_rotation']=roll
    prior=None
    groups={}
    for m in MODES:
        scores=measured[m]
        cert=[r[m]['witness'] for r in marks]
        # Membership in the forward marker certificate is a constructive lower bound.
        groups[m]=dict(
            witness_gap=[sum(a['dag']<=k<c for a,c in zip(scores,cert,strict=True)) for k in LEVELS],
            over_weaker_domain=[sum(a['dag']<=k<b['dag'] for a,b in zip(scores,prior,strict=True))
                                for k in LEVELS] if prior is not None else None,
            by_markers={})
        for name,subset in [('0',lambda n:n==0),('1',lambda n:n==1),('2',lambda n:n==2),
                          ('3',lambda n:n==3),('4+',lambda n:n>=4)]:
            chosen=[a for a,z in zip(scores,marks,strict=True) if subset(z['markers'])]
            groups[m]['by_markers'][name]=curve(chosen,'dag')
        prior=scores
    results['decomposition']=groups
    return results

if __name__=='__main__':
    if not __debug__:raise RuntimeError('requires assertions')
    cli=argparse.ArgumentParser()
    cli.add_argument('phase',choices=['inventory','diagnose'])
    cli.add_argument('folder',type=Path)
    opts=cli.parse_args()
    verify()
    show(load(opts.folder,False) if opts.phase=='inventory' else run(opts.folder))
