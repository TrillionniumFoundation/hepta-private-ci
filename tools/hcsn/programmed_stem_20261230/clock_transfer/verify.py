"""Run the frozen and supplemental readers and check all non-timing observations."""
import json,subprocess,sys
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
def read(name):return json.loads((HERE/(name.upper()+'.json')).read_bytes())
def fresh(name):
    return json.loads(subprocess.check_output([sys.executable,'-B',str(HERE/(name+'.py'))]))
def summary(report):
    counts={}
    for group in ('dev','unseen'):
        a=Counter()
        b=Counter()
        hist=Counter()
        edits=Counter()
        for panel in report[group]:
            for field in ('plain','renamed'):
                metrics=panel[field]
                for name,(good,used) in metrics['correct_and_answered'].items():
                    a[name]+=good
                    b[name]+=used
                for k,n in enumerate(metrics['by_cardinality']):hist[k]+=n
            for name,value in panel['updates'].items():
                if name in ('max_rebuilt_parents','readmitted'):continue
                edits[name]+=value
        counts[group]=dict(correct=a,accepted=b,target_cardinality=hist,edits=edits,total=sum(hist.values()))
    return counts

if __name__=='__main__':
    run=read('run')
    assert run==fresh('run')
    a,b=read('supplement'),fresh('supplement')
    assert a['erased']==b['erased']
    counts=Counter()
    for left,right in zip(a['panels'],b['panels'],strict=True):
        assert left['n']==right['n'] and left['mixed']==right['mixed']
        for name in ('dense','local'):
            for group in ('plain','renamed'):
                assert left[group][name]==right[group][name]
                counts[name]+=right[group][name]
    print(json.dumps(dict(locked=summary(run),post_hoc=counts),sort_keys=True,indent=1))
