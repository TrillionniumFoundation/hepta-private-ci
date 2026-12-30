"""Known-data diagnostics after the score rule and model thresholds have been frozen."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
LOCK = 'dff526a41dd5a3692399e2e670a4e10cd6f6e95b199429973b4531aaa553b6ba'
PINS = {'sensor_tiers/scan.py':'0f99eaa5e9ff3b69e6ccc6bbcfba4e063b2a8b34595fd5ab9740e1fee387cb18',
        'rehearsal/PATH.json':'f7717c6b6e91e6a695356ce58b339c55d368f3cd76d43417c7c590af1b973d3d'}
raw = (HERE/'LOCK.json').read_bytes()
if sha256(raw).hexdigest()!=LOCK:
    raise ValueError('changed profile')
for name,pin in json.loads(raw)['sources'].items():
    if sha256((HERE/name).read_bytes()).hexdigest()!=pin:
        raise ValueError('changed rule')
from design import build,encoded,MODES
from gate import require,scores,fuse,abstaining_pen


def transitions(parent,child,labels):
    def good(pred):
        return (pred>=0)&np.logical_and.reduce([pred==truth for truth in labels])
    def state(pred):
        return np.where(pred<0,2,np.where(good(pred),0,1))
    a,b = state(parent),state(child)
    f = np.bincount(3*a+b,minlength=9)
    changed = int(np.sum((parent>=0)&(child>=0)&(parent!=child)))
    return [*map(int,f),changed]


def compact(flows):
    t = np.array(flows,dtype='i8').sum(0)
    return dict(n=int(t[:9].sum()),correct=int(t[0]+t[3]+t[6]),wrong=int(t[1]+t[4]+t[7]),
                reject=int(t[2]+t[5]+t[8]),new_correct=int(t[6]),new_wrong=int(t[7]),
                old_correct_kept=int(t[0]),old_wrong_still_wrong=int(t[4]),
                dropped=int(t[2]+t[5]),changed=int(t[9]))


def single(u,weights):
    from knowledge_distill.compress import D,quant
    vector = quant(D.field(u,'full'))
    return [scores(vector,*w) for w in weights]


def trial(tables,profile,data):
    for path,pin in PINS.items():
        require(sha256((HERE.parent/path).read_bytes()).hexdigest()==pin,'input procedure')
    from knowledge_distill.compress import D
    from sensor_tiers.scan import data_panels
    from orbit_field import select_child as S
    groups,_ = data_panels(data)
    require([len(meta) for _,meta in groups]==[500,480,480,240],'panel lengths')
    parent = json.loads((HERE.parent/'rehearsal/PATH.json').read_bytes())['parent']
    cases = [r for group,_ in groups for r in group]
    policy = [profile['modes'][m]['threshold'] for m in MODES]
    inputs = (D.pen(np.stack([r.pen for r in cases])/50.-1),
              D.optical(np.stack([r.optical for r in cases])),D.voice([r.voice for r in cases]))
    by_sensor = {m:single(u,tables[m]) for m,u in zip(MODES,inputs,strict=True)}
    output = {}
    rows = []
    start = 0
    for group,(_,meta) in enumerate(groups):
        y = np.array([m[0] for m in meta])
        for c,ctl in enumerate(S.CONTROLS):
            ordered = S.placement(meta,ctl)
            idx = [np.asarray(ordered[m],dtype=int) for m in MODES]
            p,q = [[by_sensor[m][arm][i+start] for i,m in zip(idx,MODES,strict=True)]
                   for arm in (0,1)]
            decisions = fuse(p,q,policy)
            labels = [y[t] for t in idx]
            step = {name:transitions(decisions['parent'],a,labels)
                    for name,a in decisions.items()}
            check = step['parent']
            require(check[4]==parent[group][1][c],'old harm count')
            if c==0:
                require(ctl=='aligned' and check[0]==parent[group][0],'old aligned count')
            for k,row in step.items():
                output.setdefault(k,[]).append(row)
            rows.append([group,ctl,len(meta)])
        start += len(meta)
    require(start==1700,'panel coverage')
    taken = {q[2] for _,meta in groups for q in meta}
    xy,labels = D.pen_cell.read_rows(data,'test')
    extra = sorted(set(range(len(labels)))-taken)
    require(len(taken)==1700 and len(extra)==1798,'complement')
    p,q = single(D.pen(xy[extra]),tables['pen'])
    versions = dict(raw=fuse([p],[q],policy[:1]),threshold=abstaining_pen(p,q,policy[0]))
    remain = {which:{k:transitions(run['parent'],vote,[labels[extra]]) for k,vote in run.items()}
              for which,run in versions.items()}
    require(remain['raw']['parent'][0]==1267,'pen baseline')
    for k in ('priority','selective','double'):
        for row in output[k]:
            require(not any(row[j] for j in (1,2,3,5,9)),'old decisions changed')
    for k in remain:
        require(not any(remain[k]['selective'][j] for j in (1,2,3,5,9)),'pen preservation')
    require(remain['raw']['parent']==remain['raw']['selective'],'one-modality degeneration')
    total = {choice:{k:compact(tables[sl]) for k,tables in output.items()}
             for choice,sl in [('all',slice(None)),('aligned',slice(0,None,6))]}
    return dict(rows=rows,flows=output,pen_flows=remain,summary=total,
                pen_summary={k:{name:compact([row]) for name,row in group.items()}
                             for k,group in remain.items()})


if __name__=='__main__':
    heads,profile = build(Path(sys.argv[1]))
    require(raw==encoded(profile),'unfrozen')
    result = trial(heads,profile,Path(sys.argv[2]))
    result.update(lock=LOCK,source=PINS,reused_panels=True,authority='DENY_ALL',external_actions=0)
    sys.stdout.buffer.write(encoded(result))
