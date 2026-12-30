"""Verify the predeclared Cartesian products and exact external outcomes."""
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
TASKS=(ROOT/'TASKS').read_text().split()
MEM=['click-button-sequence','click-tab-2','click-tab-2-hard']
MOTION=['click-link','click-checkboxes','click-button-sequence','click-tab-2','enter-text','click-color']


def summary(name,tasks,seeds,modes,touch):
    key = 'condition' if name.startswith('motor_') else 'mode'
    path = ROOT/(name+'.jsonl')
    rows = list(map(json.loads,path.read_text().splitlines()))
    expected = Counter(itertools.product(tasks,seeds,modes))
    observed = Counter((r['task'],r['seed'],r[key]) for r in rows)
    if observed!=expected or any(v!=1 for v in observed.values()):
        raise ValueError('missing or duplicated trials')
    for r in rows:
        if r['touch'] is not touch or r['ok'] is not (r['end']=='terminal' and r['raw']==1):
            raise ValueError('invalid result')
        if len(r['steps'])>16 or r['vm']<len(r['steps']):
            raise ValueError('invalid trace')
        if any(not (0<=x<165 and 50<=y<360 and 1<=n<=64 and score>=100)
               for role,x,y,score,n in r['steps']):
            raise ValueError('bad action')
    stats={}
    for mode in modes:
        part=[r for r in rows if r[key]==mode]
        stats[mode]=dict(n=len(part),success=sum(r['ok'] for r in part),
                         per_task={task:sum(r['ok'] for r in part if r['task']==task) for task in tasks},
                         steps=sum(len(r['steps']) for r in part),
                         hia_vm=sum(r['vm'] for r in part),hia_native=sum(r['lerp'] for r in part))
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),stats=stats)


def verify():
    results={}
    seeds=range(41000,41020)
    for touch in (False,True):
        name='touch' if touch else 'mouse'
        results[name]=summary(name,TASKS,seeds,['full'],touch)
        results['motor_'+name]=summary('motor_'+name,MOTION,range(42000,42010),
                                         ['identity','affine','frozen','random','selected','clean'],touch)
    results['memory']=summary('memory',MEM,seeds,['theta','dual','reset','set','attention'],False)
    results['projected']=summary('projected',MEM,seeds,['compiled-'+s for s in ('0.1B','0.5B','1B')],False)
    return results


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
