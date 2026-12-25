from pathlib import Path
import ast
import hashlib
import json
import time

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'neuron_root_policy_r2_20261222_a467'
paths=[HERE/'ceiling.py',HERE/'METHOD.zh.md',HERE/'freeze.py']
paths += [PRIOR/x for x in ['common.py','root_eval.py','PROTOCOL.json',
                          'INPUT_MANIFEST.json','AUDIT_INPUT_MANIFEST.json']]
paths += sorted((PRIOR/'c_reference_v1/worlds').glob('*.json.gz'))
assert len(paths)==185
inputs={}
for p in paths:
    raw=p.read_bytes()
    if p.suffix=='.py':ast.parse(raw)
    inputs[str(p)]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
protocol={'schema':'hepta.frozen-terminal.ceiling.protocol.v1',
    'frozen_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'inputs':inputs,
    'worlds':177,'laws':['learned','independent'],'new_worlds':0,'parameter_edits':0,
    'CPU_seconds':240,'wall_seconds':480,'memory_bytes':2*1024**3}
raw=(json.dumps(protocol,sort_keys=True,indent=2)+'\n').encode()
with (HERE/'PROTOCOL.json').open('xb') as f:f.write(raw)
print(hashlib.sha256(raw).hexdigest())
