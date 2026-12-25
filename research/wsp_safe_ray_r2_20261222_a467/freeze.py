"""Freeze the ray experiment before any new checkpoint execution."""
from pathlib import Path
import ast
import hashlib
import json
import time

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'neuron_root_policy_r2_20261222_a467'
directions=['direct_anchor_occupancy_r0.0001_a0.25',
            'direct_absolute_occupancy_r0.0001_a0.5',
            'adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25']
paths=[HERE/'safe_ray.py',HERE/'freeze.py',HERE/'METHOD.zh.md']
paths += [PRIOR/name for name in ['common.py','root_eval.py','PROTOCOL.json',
          'INPUT_MANIFEST.json','AUDIT_INPUT_MANIFEST.json','AUDIT_PROTOCOL.json',
          'fit_v1/PARENT_THETA147.f64le','SELECTED.json']]
paths += sorted((PRIOR/'audit_v1/worlds').glob('*.json.gz'))
assert len(list((PRIOR/'audit_v1/worlds').glob('*.json.gz')))==177
for direction in directions:
    paths += [PRIOR/'fit_v1'/direction/name for name in ['THETA147.f64le','ACTIONS.u8.gz']]
inputs={}
for p in paths:
    raw=p.read_bytes()
    if p.suffix=='.py':ast.parse(raw)
    inputs[str(p)]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
protocol={'schema':'hepta.development.safe-ray.protocol.v1',
          'frozen_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
          'directions':directions,'constraint_modes':['learned','both'],
          'tie_margin':1e-8,'maximum_backoffs':16,'CPU_seconds':360,
          'wall_seconds':600,'memory_bytes':2*1024**3,'artifact_bytes':8*1024**2,
          'new_worlds':0,'gradient_updates':0,'inputs':inputs}
raw=(json.dumps(protocol,sort_keys=True,indent=2)+'\n').encode()
with (HERE/'PROTOCOL.json').open('xb') as f:f.write(raw)
print(json.dumps({'protocol_sha256':hashlib.sha256(raw).hexdigest(),
                  'bytes':len(raw),'input_files':len(inputs),'model_forwards':0}))
