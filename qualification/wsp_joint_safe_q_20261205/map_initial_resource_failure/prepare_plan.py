"""Metadata-only seal; no matrix solve, forward, or data generation."""
from datetime import datetime,timezone
from fractions import Fraction as F
import ast,base64,gzip,hashlib,io,json
from pathlib import Path
import tarfile

HERE=Path(__file__).resolve().parent
PRIMARY=Path('/tmp/neuron_audit_joint_safe_20261205_v1')
CERT=Path('/tmp/neuron_audit_joint_certificate_20261205_v1')
REMOTE='/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v1'
REMOTE_CERT='/home/qian-qi/.local/state/wsp-train64-joint-certificate-20261205-v1'


def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin(path,remote):
    raw=path.read_bytes();return {'path':remote,'bytes':len(raw),'sha256':sha(raw)}
def save(name,value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (HERE/name).open('xb') as f:f.write(raw)
    return raw


def main():
    cp=json.loads((CERT/'PLAN.json').read_bytes());cr=json.loads((CERT/'RESULT.json').read_bytes())
    assert sha((CERT/'PLAN.json').read_bytes())=='9974e26b5c21951cb3d9054c702135dfba6a42f90bf92f1ff89ca0307d397c94'
    assert sha((CERT/'RESULT.json').read_bytes())=='3eac004376d9100268c85c3ff77a1f157a020615e570229b2bdb9370a4fe93d9'
    assert cr['status']=='EXACT_FIXED_TARGET_INFEASIBLE' and cr['inputs_unchanged']
    inputs=cp['inputs']+cp['sources']+[
        pin(CERT/'PLAN.json',REMOTE_CERT+'/PLAN.json'),
        pin(CERT/'RESULT.json',REMOTE_CERT+'/output/RESULT.json'),
        pin(CERT/'EXACT_WITNESS.json',REMOTE_CERT+'/output/EXACT_WITNESS.json')]
    assert len({p['path'] for p in inputs})==len(inputs)
    menu_raw=(PRIMARY/'ALL_ROOT_ACTION_MENUS.json').read_bytes()
    assert sha(menu_raw)=='e63b5bd1a7da53c7070d308373106f5d21ce07f79874f2bbf854f57526dea9a8'
    targets=[]
    for root in json.loads(menu_raw)['roots']:
        for a in root['actions']:
            if a['eligible']:
                targets.append({'ordinal':root['ordinal'],'state':root['state'],'action':a['action'],
                                'joint_lower':a['joint_score'],'linear_lower':a['linear_advantage'][0],
                                'ndu_c0_lower':a['ndu_advantage_at_c0'][0]})
    targets.sort(key=lambda t:(-F(t['joint_lower']),t['ordinal'],t['action']))
    assert len(targets)==25 and targets[0]['ordinal']==7 and targets[0]['action']==2
    names=['PLAN.md','THEOREM.md','map_once.py','verify_witness.py','PRESEAL_REVIEW.md','prepare_plan.py']
    for name in names:
        if name.endswith('.py'):ast.parse((HERE/name).read_text())
    plan={'schema':'hepta.joint-safe.complete-target-map-plan.v1','status':'SEALED_BEFORE_TARGET_MAP',
          'frozen_utc':datetime.now(timezone.utc).isoformat(),'remote_directory':REMOTE,
          'fixed_targets':targets,'target_count':25,'certified_infeasible_reused':1,'new_optimizer_calls_maximum':24,
          'original_delta':'1/1048576','internal_delta':'1/524288','per_Q_roundoff':'1/34359738368',
          'L1_budget':128,'Linf_budget':16,'new_model_calls':0,'new_draws':0,'fresh64_accessed':False,'blind256_accessed':False,
          'selection_rule':'After all25 complete, first exact-qualified target in fixed exact joint-lower order; no native feedback.',
          'inputs':sorted(inputs,key=lambda p:p['path']),
          'sources':[pin(HERE/name,REMOTE+'/'+name) for name in names],
          'limits':{'CPU_soft_seconds':1600,'CPU_hard_seconds_including_cleanup':1630,'wall_seconds':1800,
                    'external_timeout_seconds':1830,'address_space_bytes':2*1024**3,'initial_free_bytes':256*1024**2,
                    'evidence_bytes':128*1024**2,'final_reserve_bytes':16*1024**2,'LP_seconds_each':60}}
    raw=save('PLAN.json',plan)
    stream=io.BytesIO()
    with tarfile.open(fileobj=stream,mode='w') as tar:
        for name in names+['PLAN.json']:
            data=(HERE/name).read_bytes();member=tarfile.TarInfo(name);member.size=len(data);member.mode=0o600;member.mtime=0
            tar.addfile(member,io.BytesIO(data))
    archive=gzip.compress(stream.getvalue(),mtime=0);(HERE/'source.tar.gz').write_bytes(archive)
    stage={'remote':REMOTE,'plan_sha256':sha(raw),'sha256':sha(archive),'bytes':len(archive),
           'files':names+['PLAN.json'],'base64':base64.b64encode(archive).decode()}
    save('STAGE.json',stage)
    print(json.dumps({k:v for k,v in stage.items() if k!='base64'},sort_keys=True))


if __name__=='__main__':main()
