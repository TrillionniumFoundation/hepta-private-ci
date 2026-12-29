"""Validate individual host receipts and recompute the frozen scores from raw labels."""
from pathlib import Path
import json
from math import exp,log,fsum
from collections import Counter
from hashlib import sha256
import numpy as np
from .panel import panel
from .run import RESEARCH
from .successor import quant,panel_input,dig,UNIT

ROOT=RESEARCH/'hcsn_owner_tick_20261228'


def check(b,reason):
    if not b:
        raise ValueError(reason)


def scores(p,y):
    check(len(p)==len(y)>0,'score alignment')
    v=[(min(1.,max(0.,x))-label)**2 for x,label in zip(p,y)]
    return [fsum(v)/len(y),log(fsum(exp(2*x) for x in v)/len(y))/2]


def read(stream):
    return [json.loads(s) for s in stream.read_text().splitlines()]


def verify(rows,allow_partial=False):
    cases=panel(json.loads((ROOT/'raw.json').read_bytes()))
    check(cases==json.loads((ROOT/'panel.json').read_bytes()),'panel extraction')
    valid=[r for r in cases if not r.get('missing')]
    check(0<len(rows)<=len(valid) and (allow_partial or len(valid)==len(rows)),'missing records')
    hia=json.loads((ROOT/'native.json').read_bytes())['results'][0]
    check(hia['size']=='0.1B','HIA scale')
    methods=('admit','never','always','constant','laplace','readonly','last')
    statistics={k:[] for k in methods}
    targets=[]
    commits=[]
    duration=[]
    changes=[]
    for row,task in zip(rows,valid):
        y=task['y']
        check(row['repo']==task['repo'] and row['inputs']==dig(quant(panel_input([y]*8)[0][0])),'input')
        entry=hia['rows'][sum(y[:4])]
        check(row['prior']==(1+sum(y[:4]))/6,'prior')
        check(row['candidate']==entry['weight_sha256'] and row['changed']==entry['changed'],'candidate')
        a,b=row['qualify']
        check(len(a)==len(b)==2 and all(0<=t<=1 for t in [*a,*b]),'metric bounds')
        accept=all(x<z for x,z in zip(b,a))
        check(row['take']==accept and row['active']==(row['candidate'] if accept else hia['base']),'gate')
        values=row['estimates']
        check(tuple(values)==methods and values['admit']==values['always' if accept else 'never'],'effect')
        check(values['constant']==[row['prior']]*7 and values['last']==y[8:15],'simple references')
        check(values['laplace']==[(sum(y[:i])+1)/(i+2) for i in range(9,16)],'causality')
        check(values['readonly']==[(p+row['prior'])/2 for p in values['never']],'algebra')
        check(row['split']==[8,12] and row['first_prediction_q24']==2*row['last_parent_q24']-UNIT,'prior')
        check(row['first_active_q24']==int(values['admit'][0]*UNIT) and
              row['first_parent_q24']==int(values['never'][0]*UNIT),'first request')
        changes.append(sum(int(a!=b) for a,b in zip(values['admit'],values['never'])))
        commits.append((task['repo'],accept,values['admit'][0]!=values['never'][0]))
        duration.append([row['write_seconds'],sum(row['timing'])])
        targets.extend(y[9:])
        for k in methods:
            s=scores(values[k],y[9:])
            check(max(abs(x-z) for x,z in zip(row['test'][k],s))<3e-15,'score drift')
            statistics[k].append(s)
    y=np.array(targets)
    refs=np.array(statistics['never'])
    def summary(k):
        u=np.array(statistics[k])
        p=np.array([v for r in rows for v in r['estimates'][k]])
        d=u[:,0]-refs[:,0]
        return dict(brier=float(u[:,0].mean()),risk=float(u[:,1].mean()),
                    better=int((d<0).sum()),equal=int((d==0).sum()),worse=int((d>0).sum()),
                    failure_brier=float(np.mean(p[y==0]**2)) if np.any(y==0) else None,
                    success_brier=float(np.mean((1-p[y==1])**2)) if np.any(y==1) else None,
                    missed_at_half=int(np.count_nonzero((p>=.5)&(y==0))),
                    false_alarm_at_half=int(np.count_nonzero((p<.5)&(y==1))))
    return dict(repositories=len(rows),targets=len(y),failures=int(sum(y==0)),
        all_success_streams=sum(all(q['y']) for q in valid[:len(rows)]),
        accepted=sum(r['take'] for r in rows),first_changed=sum(s[2] for s in commits),
        changed_forecasts=sum(changes),max_readonly_difference=max(abs(x-z)
            for r in rows for x,z in zip(r['estimates']['always'],r['estimates']['readonly'])),
        reports={k:summary(k) for k in methods},decisions=commits,
        total_seconds=dict(zip(['physical_copy_and_check','three_process_runs'],np.sum(duration,axis=0).tolist())))


if __name__=='__main__':
    print(json.dumps(verify(read(ROOT/'successors.jsonl')),indent=2,allow_nan=False))
