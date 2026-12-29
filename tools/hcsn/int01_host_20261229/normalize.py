"""Independently verify source pins, Q24 feature construction, physical identities and carry links."""
from hashlib import sha256
import argparse
import ast
import json
import math
from pathlib import Path
import re
import struct

RUNTIME='9d5fdfa8715766f47ee39205bd44836e82804f9986f6aee5cfddbaf93a4a5a35'
BRIDGE='0f125857a6a59050609fd560470d750df3fa08eaa2ca2081f0f6daa26fd3bdcf'
PANEL='36aa5723060985dc1b59b0aa1af9e89052043aaec4aa34b57392febeff93df46'
SIZES=['0.1B','0.5B','1B']
Q=1<<24
FRAMES={'0.1B': '6dcde7cba91752b47f18b0abe8458c4cb1505582c3736f4f0e543fc22ccb663b', '0.5B': '51813cf38e2e7f9de92fa3a67ec84e8e608a7798bd4f422c2f626e8ce2ecbc71', '1B': 'c5f33d650010a77096150767a5253d9016314bb80ac46420e72ddd2049fd0460'}


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return sha256(b).hexdigest()


def canonical(a):
    return json.dumps(a,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def checked(path,pin):
    raw=path.read_bytes()
    need(sha(raw)==pin,path.name)
    return raw


def f32(value):
    return struct.unpack('<f',struct.pack('<f',value))[0]


def features(i,y):
    vals=[2*y-1,i%3-1,2*(i%2)-1,int(i%5==0)]
    vals+=list(map(abs,vals))
    vals+=[(3*i+7*j)%17/16 for j in range(4)]
    vals+=[int((i+j)%3!=0 and i%7!=0) for j in range(4)]
    return [round(x*Q) for x in vals+[f32(math.sqrt(1-x*x)) for x in vals]]


def context(repo,model):
    research=repo/'research'
    src=repo/'tools/hcsn'
    bridge=json.loads(checked(research/'hcsn_int01_20261229/BRIDGE.json',BRIDGE))
    panel=json.loads(checked(research/'hcsn_forward_panel_20261229/PREDICTIONS.json',PANEL))
    entries=[r for r in panel['panel'] if r.get('workflow')==8857134 and r['repo']=='vuejs/core']
    need(len(entries)==1,'public panel')
    need(sha(canonical(model['source']))==RUNTIME==model['runtime_sha256'],'source identity')
    for name,pin in model['source'].items():
        checked(src/name,pin)
    m=ast.parse((src/'standalone_20261228/hcsn.py').read_bytes())
    pins=next(ast.literal_eval(n.value) for n in m.body if isinstance(n,ast.Assign)
              and len(n.targets)==1 and getattr(n.targets[0],'id','')=='PINS')
    return bridge,entries[0]['history'][:6],pins


def validate(repo,x):
    bridge,history,pins=context(repo,x)
    size=x['size']
    need(x['model_id']=='hcsn-renewal-'+size and size in SIZES,'model id')
    need(x['workflow']==8857134 and x['panel']==PANEL and x['prefix']==history,'history')
    need(x['physical']==bridge['physical'] and len(x['generations'])==2,'profile')
    need(x['encoder_sha256']==x['source']['forward_panel_20261229/commit.py'],'encoder')
    prior=next(t for t in bridge['results'] if t['size']==size)
    y=[i[-1] for i in history]
    need(sum(y[:4])==3,'fixed edit index')
    result={'size':size,'generations':[]}
    forecast=[0]*8
    state=sha(b'hcsn.frame.f32.q24.v1'+bytes(64))
    for gen,row in enumerate(x['generations'],1):
        manifest={k:v for k,v in row.items() if k not in ('manifest_sha256','steps')}
        need(sha(canonical(manifest))==row['manifest_sha256'],'manifest')
        need(row['generation']==gen and len(row['steps'])==2 and row['model_id']==x['model_id'],'generation')
        base=dict(size=size,mode='first',parent=pins[size][0],drive=pins[size][1])
        if gen==2:
            base.update(pred_row=prior['candidates'][3]['patch_sha256'],successes=3)
        need(row['base']==base,'base model')
        need(row['runtime_sha256']==RUNTIME and row['start_state']==state,'start state')
        candidate=prior if gen==1 else prior['candidates'][3]
        need(row['weights_sha256']==candidate['base_sha256' if gen==1 else 'weights_sha256']
             and row['seven_heads_sha256']==candidate['seven_heads_sha256'],'physical object')
        need(row['state_policy']==('reset' if gen==1 else 'carry') and row['successes']==candidate.get('successes')
             and row['patch_sha256']==candidate.get('patch_sha256'),'edit')
        normalized={k:row[k] for k in ['model_id','generation','weights_sha256','seven_heads_sha256',
                                         'manifest_sha256','runtime_sha256','start_state','patch_sha256']}
        normalized.update(carry_forecast=gen!=1,encoder_sha256=x['encoder_sha256'],steps=[])
        for i,step in enumerate(row['steps'],1):
            index=2*gen+i-1
            need(step['source_index']==index and step['index']==i,'index')
            need(step['input_q24']==features(index,y[index]),'features')
            need(step['prediction_q24']==forecast and step['before']==state,'carry')
            scores=step['scores_q24']
            need(len(scores)==28 and step['drive_q24']==scores[:8],'drive')
            forecast=[2*n-Q for n in scores[8:12]]+scores[4:8]
            need(forecast==step['forecast_q24'],'forecast')
            need(all(type(v) is int and abs(v)<=8*Q for v in step['input_q24']+scores+forecast),'Q24')
            state=step['after']
            need(state!=step['before'] and all(re.fullmatch('[0-9a-f]{64}',step[k])
                 for k in ['after','hidden_sha256','state_sha256']),'state ids')
            need(all(type(step[k]) is int and step[k]>0 for k in ['latency_micros','observed_memory_bytes',
                                                                     'process_peak_bytes']),'cost')
            normalized['steps'].append({k:step[k] for k in ['index','input_q24','scores_q24','prediction_q24',
                              'before','after','latency_micros','observed_memory_bytes','process_peak_bytes']})
        result['generations'].append(normalized)
    return result


def evidence(repo,sizes):
    need(sizes==SIZES[:len(sizes)] and sizes,'profile order')
    rows=[]
    actual={}
    for size in sizes:
        raw=checked(repo/f'research/hcsn_physical_frames_20261229/{size}.json',FRAMES[size])
        model=json.loads(raw)
        need(raw==canonical(model)+b'\n' and model['size']==size,'raw input')
        rows.append(validate(repo,model))
        actual[size]=sha(raw)
    return canonical(rows),actual


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--number',type=int,choices=[1,2,3],default=3)
    a=p.parse_args()
    b,raw=evidence(a.repo,SIZES[:a.number])
    a.out.write_bytes(b)
    print(sha(b),raw)
