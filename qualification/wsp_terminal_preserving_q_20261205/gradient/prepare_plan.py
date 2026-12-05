"""Seal the fixed terminal gradient source and existing numerical inputs locally."""
from pathlib import Path
from datetime import datetime, timezone
import base64
import gzip
import hashlib
import io
import json
import tarfile

ROOT=Path(__file__).resolve().parent
REMOTE='/home/qian-qi/.local/state/wsp-terminal-q-gradient-20261205-v1'


def encoded(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    inputs=json.loads((ROOT/'INPUT_PINS.json').read_bytes())
    names=['prior_train_once.py','train_terminal_once.py','prior_train_joint_once.py','TRAINING_DERIVATION.patch','prepare_plan.py','INPUT_PINS.json','PLAN.md']
    sources=[dict(path=REMOTE+'/'+n,**pin((ROOT/n).read_bytes())) for n in names]
    assert sources[0]['sha256']=='07785606337baf188b17aafa7689c51f2b241b0657d1ff67dafb58c78fae2092'
    assert len(inputs)==37 and len({x['path'] for x in inputs})==37
    by_name={Path(x['path']).name:x for x in inputs}
    assert by_name['COMMON_LP.npz']['sha256']=='032ac122cab7f55361ce819f42e28fad4a513ea7c40ec7d159569ca2d16f4b67'
    assert by_name['02.TARGET.json']['sha256']=='20a6441a808ba2491622b0b2a675fed7f2395b23c8e593a6ae03b5c77fd15e62'
    plan={'schema':'hepta.terminal-preserving-q.matched-gradient-plan.v1','status':'SEALED_BEFORE_FIRST_TRAINING_STEP',
          'frozen_utc':datetime.now(timezone.utc).isoformat(),'remote':REMOTE,'sources':sources,'inputs':inputs,
          'allowed_parameters':147,'protected_words':4177,'preservation_rows':34876,'target_rows':2,'total_rows':34878,
          'target':{'ordinal':43,'state':19506,'action':5},'coordinate_order':'three [48 Q weights, bias] blocks',
          'original_delta':'1/1048576','internal_delta':'1/524288','per_Q_roundoff':'1/34359738368',
          'L1_budget':128,'Linf_budget':16,'methods':['fista','adam'],
          'training_steps_per_method_cap':50000,'training_cpu_seconds_per_method_cap':180,
          'training_wall_seconds_per_method_cap':240,'threshold_check_every':250,
          'stopping_threshold':'max internal violation <= original_delta / 4',
          'fista_step':'unchanged induced norm product with fixed outward numerical factor from prior source',
          'adam':{'learning_rate':.01,'beta1':.9,'beta2':.999,'epsilon':1e-8},
          'initial_displacement':'zero relative to trained608e','LP_solution_candidate_duals_excluded':True,
          'fresh64_accessed':False,'blind256_accessed':False,'new_model_calls':0,'new_draws':0,'new_LP_calls':0,
          'whole_job_cpu_soft_seconds':450,'whole_job_cpu_hard_seconds':465,'whole_job_wall_seconds':600,
          'minimum_initial_free_bytes':256*1024**2,'memory_bytes':2*1024**3,
          'numpy_version':'2.3.5','scipy_version':'1.16.3','host':'rog','executable':'/usr/bin/python3',
          'cpu_quota_percent':100,'nice':19,'outer_timeout_seconds':630}
    raw=encoded(plan)
    with (ROOT/'PLAN.json').open('xb') as f:f.write(raw)
    payload=io.BytesIO()
    with tarfile.open(fileobj=payload,mode='w') as t:
        for name in names+['PLAN.json']:
            data=(ROOT/name).read_bytes();info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o600;info.mtime=0;t.addfile(info,io.BytesIO(data))
    stage=gzip.compress(payload.getvalue(),mtime=0);(ROOT/'STAGE.tar.gz').write_bytes(stage);(ROOT/'STAGE.b64').write_bytes(base64.b64encode(stage))
    receipt={'plan':pin(raw),'stage':pin(stage),'sources':sources,'inputs':len(inputs),'input_bytes':sum(x['bytes'] for x in inputs)}
    (ROOT/'STAGE.json').write_bytes(encoded(receipt));print(json.dumps(receipt,sort_keys=True))


if __name__=='__main__':main()
