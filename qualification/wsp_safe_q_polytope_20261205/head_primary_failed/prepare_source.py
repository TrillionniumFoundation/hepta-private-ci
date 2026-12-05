"""Seal an immutable input/source staging packet, without creating candidates."""
from pathlib import Path
from datetime import datetime, timezone
import ast
import base64
import gzip
import hashlib
import io
import json
import tarfile

HERE=Path(__file__).resolve().parent
REMOTE='/home/qian-qi/.local/state/wsp-safe-q-head-ablation-20261204-v1'
FEATURE='/home/qian-qi/.local/state/wsp-train64-features-20261204-v3'
READER='/home/qian-qi/work/wsp-fit53-fixed-reference-20261204-v1'
COMPILED='/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1'
FULL_NATIVE='/home/qian-qi/.local/state/wsp-train64-safe-action-native-20261204-v1'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def save(name,value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with (HERE/name).open('xb') as stream:stream.write(raw)
    return raw


def main():
    old=json.loads((HERE.parent/'native_qualification/PLAN.json').read_bytes())
    inputs={}
    for row in old['inputs']:
        p=row['path']
        wanted=(p.startswith(FEATURE+'/artifacts/') or p.startswith(READER+'/') or
                (p.startswith(FEATURE+'/extraction/') and (p.endswith('.response.json.gz') or p.endswith('/RESULT.json') or p.endswith('/EXECUTION_FREEZE.json'))) or
                p in [COMPILED+'/output/PROPOSAL_MODEL.json',COMPILED+'/output/RESULT.json'])
        if wanted:inputs[p]=row
    full_raw=(HERE.parent/'native_qualification/RESULT.json').read_bytes()
    assert sha(full_raw)=='0e9d4518b737c27c7b7c38fcc6f1760d52b85aa0e8039bd1cb4e47e2ce732290'
    full=json.loads(full_raw)
    inputs[FULL_NATIVE+'/output/RESULT.json']={'path':FULL_NATIVE+'/output/RESULT.json','bytes':len(full_raw),'sha256':sha(full_raw)}
    for call in full['calls']:
        row=call['response'];inputs[row['path']]=row
    files=['ablation_once.py','independent_graph.py','NATIVE_PLAN.md','prepare_source.py','derive_source.py',
           'PRIOR_GRADIENT_NATIVE_SOURCE.py','SOURCE_DERIVATION.patch','SOURCE_DERIVATION.json','HEAD_PARTITION.json','PRIOR_PLAN_DRAFT.md']
    sources=[]
    for name in files:
        raw=(HERE/name).read_bytes()
        if name.endswith('.py'):ast.parse(raw)
        sources.append({'path':REMOTE+'/'+name,'bytes':len(raw),'sha256':sha(raw)})
    plan={'schema':'hepta.safe-q.six-head-source-plan.v1','frozen_utc':datetime.now(timezone.utc).isoformat(),
          'remote':REMOTE,'inputs':list(inputs.values()),'sources':sources,'new_model_calls':0,
          'optimizer_calls':0,'new_draws':0,'scientific_masks':['wait_only','read_only','repair_only','without_wait','without_read','without_repair'],
          'stage_action':'prepare exact six models and seal PLAN; do not run native'}
    raw=save('SOURCE_PLAN.json',plan);files.append('SOURCE_PLAN.json')
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w')as arc:
        for name in files:
            b=(HERE/name).read_bytes();info=tarfile.TarInfo(name);info.size=len(b);info.mode=0o600;info.mtime=0
            arc.addfile(info,io.BytesIO(b))
    tar=gzip.compress(buffer.getvalue(),mtime=0)
    with (HERE/'source.tar.gz').open('xb')as f:f.write(tar)
    stage={'remote':REMOTE,'files':files,'bytes':len(tar),'sha256':sha(tar),'plan_sha256':sha(raw),'base64':base64.b64encode(tar).decode()}
    save('STAGE.json',stage)
    print(json.dumps({k:v for k,v in stage.items() if k!='base64'}))


if __name__=='__main__':main()
