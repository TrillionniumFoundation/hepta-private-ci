"""Metadata-only final seal. Does not import the solver or read remote data."""
from datetime import datetime,timezone
import ast,base64,gzip,hashlib,io,json
from pathlib import Path
import tarfile

HERE=Path(__file__).resolve().parent
OLD=Path('/tmp/neuron_audit_joint_safe_20261205_v1')
REMOTE='/home/qian-qi/.local/state/wsp-train64-joint-certificate-20261205-v1'
PRIMARY='/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1'


def sha(raw): return hashlib.sha256(raw).hexdigest()
def pin(path,remote=None):
    raw=path.read_bytes()
    return {'path':remote or str(path),'bytes':len(raw),'sha256':sha(raw)}
def save(name,value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
    with (HERE/name).open('xb') as stream: stream.write(raw)
    return raw


def main():
    primary=json.loads((OLD/'PLAN.json').read_bytes())
    result=json.loads((OLD/'RESULT.json').read_bytes())
    seal=json.loads((OLD/'SAFE_SET_AND_TARGET_SEAL.json').read_bytes())
    assert sha((OLD/'PLAN.json').read_bytes())=='d0e3c7d3f377a02d074e35483019cee4c2d37d389c12ea3aa919254ddef7f537'
    assert sha((OLD/'RESULT.json').read_bytes())=='7cb8670f033ec0556abfd9d20bbf69b50d616fc61d5a3afe9dcac8fa8ac2be4c'
    assert result['solver_status']==2 and result['status']=='NO_ACCEPTED_NUMERICAL_PROPOSAL'
    inputs=[p for p in primary['inputs'] if '/extraction/' in p['path'] or p['path'].endswith('/TRAINED_MODEL.json')]
    inputs+=primary['sources']
    inputs += [pin(OLD/'PLAN.json',PRIMARY+'/PLAN.json'),
               pin(OLD/'RESULT.json',PRIMARY+'/output/RESULT.json'),
               pin(OLD/'SOLVER_OUTPUT.json',PRIMARY+'/output/SOLVER_OUTPUT.json'),
               pin(OLD/'SAFE_SET_AND_TARGET_SEAL.json',PRIMARY+'/output/SAFE_SET_AND_TARGET_SEAL.json'),
               pin(OLD/'ALL_ROOT_ACTION_MENUS.json',PRIMARY+'/output/ALL_ROOT_ACTION_MENUS.json'),
               result['numerical_lp'],seal['hidden'],seal['descriptions']]+seal['safe_actions']
    unique={p['path']:p for p in inputs}
    assert len(unique)==len(inputs)
    names=['THEOREM.md','PLAN.md','certificate.py','verify_witness.py','PRESEAL_REVIEW.md','prepare_plan.py']
    for name in names:
        if name.endswith('.py'):ast.parse((HERE/name).read_text())
    plan={'schema':'hepta.joint-safe.fixed-target-certificate-plan.v1','status':'SEALED_BEFORE_DUAL_PROPOSAL',
          'frozen_utc':datetime.now(timezone.utc).isoformat(),'remote_directory':REMOTE,
          'primary_plan_sha256':sha((OLD/'PLAN.json').read_bytes()),'primary_result_sha256':sha((OLD/'RESULT.json').read_bytes()),
          'fixed_target':seal['target'],'original_delta':'1/1048576','per_Q_roundoff':'1/34359738368',
          'maximum_dual_optimizer_calls':1,'candidate_optimizer_calls':0,'new_model_calls':0,'new_draws':0,
          'fresh64_accessed':False,'blind256_accessed':False,
          'inputs':sorted(inputs,key=lambda p:p['path']),
          'sources':[pin(HERE/name,REMOTE+'/'+name) for name in names],
          'limits':{'cpu_soft_seconds':180,'cpu_hard_seconds_including_cleanup':200,'wall_seconds':240,
                    'external_timeout_seconds':270,'address_space_bytes':2*1024**3,'initial_free_bytes':128*1024**2,
                    'evidence_bytes':32*1024**2,'final_reserve_bytes':8*1024**2}}
    plan_raw=save('PLAN.json',plan)
    stream=io.BytesIO()
    with tarfile.open(fileobj=stream,mode='w') as archive:
        for name in names+['PLAN.json']:
            raw=(HERE/name).read_bytes(); member=tarfile.TarInfo(name)
            member.size=len(raw);member.mode=0o600;member.mtime=0;archive.addfile(member,io.BytesIO(raw))
    archive=gzip.compress(stream.getvalue(),mtime=0)
    (HERE/'source.tar.gz').write_bytes(archive)
    stage={'remote':REMOTE,'bytes':len(archive),'sha256':sha(archive),'base64':base64.b64encode(archive).decode(),
           'plan_sha256':sha(plan_raw),'files':names+['PLAN.json']}
    save('STAGE.json',stage)
    print(json.dumps({k:v for k,v in stage.items() if k!='base64'},sort_keys=True))


if __name__=='__main__':main()
