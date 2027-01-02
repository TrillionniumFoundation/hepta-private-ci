from pathlib import Path
import json
import numpy as np
from statistics import mean,median,stdev
here=Path(__file__).resolve().parent
root=here.parent
def read(path):return json.loads(path.read_bytes())
def stats(m):
    x=m['public']
    return [100*x['correct']/3498,m['updates'],m['wall_ns']*1e-9]
def aggregate(rows):
    value={}
    for name in sorted({a.split('_')[0] for a in rows}):
        table=[stats(rows[f'{name}_{seed}']) for seed in (123,456,789)]
        score,steps,sec=zip(*table)
        value[name]={'mean':mean(score),'seed_sd':stdev(score),'median_s':median(sec),'steps':steps}
    return value
r=here/'recovered'
m=root/'matched_baselines/recovered'
hx=read(r/'RESULT.json')['models']
base=read(m/'run001_RESULT.json')['models']
a=read(r/'AUDIT.json')
initial=read(here/'AUDIT.json')
fixed={k:v['stops']['updates'] for k,v in {**hx,**base}.items()}
for k in a['scores']:
    if k.endswith('_updates'):assert a['scores'][k]==initial['scores'][k]
assert a['passed'] and not any(v['winner_diff'] for v in a['scores'].values())
interleave=read(m/'interleave001_RESULT.json')['models']
assert all(v['params_bitwise_same'] for v in interleave.values())
s={'updates':aggregate(fixed),'interleaved_1s':aggregate(interleave)}
s['frozen_effects']={}
for k in ['NoWait','NoPrice','NoRec','Mid','Last','Interior']:
    blocks=[a['scores'][f'Flow_{seed}_updates']['frozen_intervention'][k] for seed in [123,456,789]]
    s['frozen_effects'][k]={name:sum(q[name] for q in blocks) for name in blocks[0]}
s['fd_abs_error']=max(g['abs_error'] for arm in read(r/'GRADIENT.json').values() for g in arm['directions'])
s['replay_peak']=a['peak']
s['residual_max']=max(read(r/'MAXERR.json').values())
s['physical_cpu_affinity']=read(r/'RESULT.json')['affinity']
s['controls_cpu_affinity']=read(m/'run001_RESULT.json')['affinity']
if __name__=='__main__':print(json.dumps(s,indent=2))

